"""Private S3-API evidence store for cluster-resident campaigns (DigitalOcean Spaces live, MinIO on kind).

Standard library only (AWS Signature Version 4), so the controller image needs no SDK. Credentials and the endpoint
come from the environment, never from a file in Git:

  NS_EVIDENCE_ENDPOINT    https://sfo3.digitaloceanspaces.com  (MinIO: http://minio.bench-control.svc:9000)
  NS_EVIDENCE_BUCKET      the campaign's bucket
  NS_EVIDENCE_ACCESS_KEY / NS_EVIDENCE_SECRET_KEY
  NS_EVIDENCE_REGION      signing region (Spaces: the endpoint's region, e.g. sfo3; MinIO: us-east-1)
  NS_EVIDENCE_ADDRESSING  virtual (Spaces, documented) | path (MinIO)

Objects are written with `x-amz-acl: private`. Only the calls a campaign needs exist: put, get, list, delete, and the
bucket create/delete/head that `campaign.py` uses for MinIO and for `close`.
"""
import datetime as dt
import hashlib
import hmac
import http.client
import io
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

EMPTY = hashlib.sha256(b'').hexdigest()
NS = '{http://s3.amazonaws.com/doc/2006-03-01/}'
# First and longest pause (doubling) after a failed store operation or tunnel attempt: the harness's one back-off, used
# by the in-cluster controller here (Riding), by prepaid status polling and by rehearse.Forward.hold (prepaid.BACKOFF).
BACKOFF = (10, 60)
# Broken answers allowed in one object read (Store.fetch), when read_tries > 1 or for `fetch` itself.
CONTINUATIONS = 8
# Smallest range asked after a break (Store.fetch).
MIN_PART = 1 << 20


class StoreError(RuntimeError):
    def __init__(self, status, code, detail=''):
        super().__init__('EVIDENCE_STORE_%s' % (code or status))
        self.status, self.code, self.detail = status, code, detail


def transient(error):
    """A failure the store may answer differently later: no answer (refused, reset, timed out, name not resolved while
    the Service has no endpoint) or a 5xx/429 answer. A 4xx answer (missing key, refused signature) is an answer."""
    if isinstance(error, StoreError):
        return error.status == 429 or (isinstance(error.status, int) and error.status >= 500)
    return isinstance(error, (urllib.error.URLError, OSError, http.client.HTTPException))


def broken_read(error):
    """An answer that broke off: a body cut short, or a connection reset (raised directly or wrapped by urllib)."""
    if isinstance(error, urllib.error.URLError) and not isinstance(error, urllib.error.HTTPError):
        error = error.reason
    return isinstance(error, (http.client.IncompleteRead, ConnectionResetError, ConnectionAbortedError, BrokenPipeError))


class Outage:
    """A reported signal, never a gate: the windows in which store operations failed transiently, each with its start,
    its end (the first operation answered after it; null while it lasts) and the operations that failed in it."""

    def __init__(self):
        self.windows, self.current, self.lock = [], None, threading.Lock()

    def failed(self, op, error, at):
        with self.lock:
            if self.current is None:
                self.current = {'startedAt': at, 'endedAt': None, 'operationsRetried': 0, 'operations': {},
                                'firstError': (type(error).__name__ + ': ' + str(error))[:200]}
                self.windows.append(self.current)
            self.current['operationsRetried'] += 1
            self.current['operations'][op] = self.current['operations'].get(op, 0) + 1
            self.current['lastError'] = (type(error).__name__ + ': ' + str(error))[:200]

    def answered(self, at):
        with self.lock:
            if self.current is not None:
                self.current['endedAt'] = at
                self.current = None

    def report(self):
        with self.lock:
            windows = [dict(w, operations=dict(w['operations'])) for w in self.windows]
        return {'version': 1, 'kind': 'store-outage', 'use': 'signal', 'windows': windows,
                'operationsRetried': sum(w['operationsRetried'] for w in windows)}


class Riding:
    """The store, with each object operation asked again on a transient failure (BACKOFF, doubling) until `deadline` (a
    clock reading, the case deadline): a store outage costs time, not the case. At least one try is always made; the
    last failure is raised once the deadline has passed. Every failure and the first answer after it go to `outage`."""

    def __init__(self, store, deadline, *, clock=time.time, sleep=time.sleep, outage=None):
        self.store, self.deadline, self.clock, self.sleep = store, deadline, clock, sleep
        self.outage = outage or Outage()

    def __getattr__(self, name):   # describe, bucket, ... : the plain store's
        return getattr(self.store, name)

    def ask(self, op, *args):
        pause = BACKOFF[0]
        while True:
            try:
                value = getattr(self.store, op)(*args)
            except Exception as error:
                if not transient(error):
                    raise
                self.outage.failed(op, error, self.clock())
                left = self.deadline - self.clock()
                if left <= 0:
                    raise
                self.sleep(min(pause, left))
                pause = min(BACKOFF[1], pause * 2)
                continue
            self.outage.answered(self.clock())
            return value

    def put(self, key, body, content_type='application/octet-stream'):
        return self.ask('put', key, body, content_type)

    def get(self, key):
        return self.ask('get', key)

    def digest(self, key):
        if not hasattr(self.store, 'digest'):   # a store that only answers whole bodies
            body = self.get(key)
            return hashlib.sha256(body).hexdigest(), len(body)
        return self.ask('digest', key)

    def delete(self, key):
        return self.ask('delete', key)

    def list(self, prefix=''):
        return self.ask('list', prefix)


def _sign(key, msg):
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def _quote(value, safe='/'):
    return urllib.parse.quote(value, safe=safe + '-_.~')


class Store:
    def __init__(self, endpoint, bucket, access_key, secret_key, region='us-east-1', addressing='path', timeout=60,
                 opener=None, read_tries=1, sleep=time.sleep):
        parsed = urllib.parse.urlsplit(endpoint)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc:
            raise ValueError('EVIDENCE_STORE_ENDPOINT')
        if addressing not in ('path', 'virtual'):
            raise ValueError('EVIDENCE_STORE_ADDRESSING')
        if not bucket or not access_key or not secret_key:
            raise ValueError('EVIDENCE_STORE_CREDENTIALS')
        self.scheme, self.host, self.bucket = parsed.scheme, parsed.netloc, bucket
        self.access_key, self.secret_key, self.region = access_key, secret_key, region
        self.addressing, self.timeout = addressing, timeout
        self.opener = opener or urllib.request.urlopen
        # Tries of one read (GET, HEAD) whose answer broke off: a body cut short (IncompleteRead) or a reset connection.
        # 1 = no retry (the controller's Riding retries on its own). The workstation's collect reads large objects
        # through a port-forward that can cut one stream and stay alive (SOAK s6, 2026-12-06: IncompleteRead at
        # 850,919,453 of 860,463,403 bytes), so it sets more (campaign.COLLECT_READ_TRIES), with the one back-off.
        self.read_tries, self.sleep = read_tries, sleep

    @classmethod
    def from_env(cls, env=None, bucket=None):
        env = os.environ if env is None else env
        return cls(env.get('NS_EVIDENCE_ENDPOINT', ''), bucket or env.get('NS_EVIDENCE_BUCKET', ''),
                   env.get('NS_EVIDENCE_ACCESS_KEY', ''), env.get('NS_EVIDENCE_SECRET_KEY', ''),
                   env.get('NS_EVIDENCE_REGION', 'us-east-1'), env.get('NS_EVIDENCE_ADDRESSING', 'path'))

    def describe(self):
        """Safe to log: no credentials."""
        return {'endpoint': '%s://%s' % (self.scheme, self.host), 'bucket': self.bucket, 'addressing': self.addressing}

    def _target(self, key):
        if self.addressing == 'virtual':
            return self.bucket + '.' + self.host, '/' + _quote(key) if key else '/'
        return self.host, '/' + self.bucket + ('/' + _quote(key) if key else '')

    def request(self, method, key='', query=None, body=b'', headers=None, bucket_level=False):
        tries = self.read_tries if method in ('GET', 'HEAD') else 1
        pause = BACKOFF[0]
        for attempt in range(1, tries + 1):
            try:
                if method == 'GET' and tries > 1:
                    return self._whole(key, query, headers, bucket_level)
                return self._request(method, key, query, body, headers, bucket_level)
            except Exception as error:
                if attempt == tries or not broken_read(error):
                    raise
                self.sleep(pause)
                pause = min(BACKOFF[1], pause * 2)

    def _whole(self, key, query, headers, bucket_level):
        """GET of a whole object through `fetch` (bytes of a broken answer never kept); (200, body)."""
        if query or bucket_level:   # a listing or a bucket read: one answer, asked again whole (`request`)
            return self._request('GET', key, query, b'', headers, bucket_level)
        out = io.BytesIO()
        self.fetch(key, out, headers)
        return 200, out.getvalue()

    def fetch(self, key, out, headers=None):
        """Write one object into the binary file `out` (from its current position) and return (sha256, bytes).

        Bytes of an answer that broke off are never kept. A store may write its own error text into a body it has
        started and then cut it: SeaweedFS 3.97 (`weed server`, the transient store) cuts a GET that streams longer than
        about ten seconds with `read chunk: context canceled` followed by up to its write buffer of the right bytes
        (COLLECT-PATH-INTEGRITY, 2026-12-18, reproduced on kind; the 12-17 soak's PACKET_FILE_ALTERED). Continuing such a
        body from where it ended kept the text and skipped as many bytes, at the right length. So the object is asked
        whole; after a break the rest is asked in ranges of half what the broken answer delivered (at least MIN_PART),
        each kept only when it arrived whole, and a broken range is asked again at half its size. A reset before any
        byte is asked again after the one back-off. At most CONTINUATIONS breaks, then StoreError OBJECT_CUT; a range
        answer that does not start at the asked offset is RANGE_NOT_CONTINUED. The caller still compares the digest
        with the seal (campaign.collect): this keeps the store's error text out, the seal proves the content."""
        base = out.tell()
        digest, got, total, part, breaks, pause = hashlib.sha256(), 0, None, None, 0, BACKOFF[0]
        while total is None or got < total:
            ask, answer = dict(headers or {}), {}
            if part is not None:
                ask['range'] = 'bytes=%d-%d' % (got, min(got + part, total) - 1)
            h, received = digest.copy(), [0]

            def sink(chunk):
                h.update(chunk)
                out.write(chunk)
                received[0] += len(chunk)
            out.seek(base + got)
            try:
                status, _ = self._request('GET', key, None, b'', ask, False, answer, sink=sink)
            except Exception as error:
                if not broken_read(error):
                    raise
                breaks += 1
                if breaks > CONTINUATIONS:
                    raise StoreError(None, 'OBJECT_CUT', '%d of %s bytes after %d breaks' % (got, total, CONTINUATIONS)) from None
                out.seek(base + got)
                out.truncate()
                if total is None and answer.get('content-length'):
                    total = int(answer['content-length'])
                if received[0] == 0 and not isinstance(error, http.client.IncompleteRead):
                    self.sleep(pause)   # no answer body at all: the one back-off, as a reset whole read had
                    pause = min(BACKOFF[1], pause * 2)
                if total is not None:
                    part = max(MIN_PART, min(part or total, received[0]) // 2)
                continue
            if part is None:
                total = received[0]
            else:
                start, _, size = (answer.get('content-range') or '').partition(' ')[2].partition('-')
                if status != 206 or start != str(got) or size.partition('/')[2] != str(total):
                    raise StoreError(status, 'RANGE_NOT_CONTINUED', 'Content-Range %r at %d' % (answer.get('content-range'), got))
            got += received[0]
            digest = h
        return digest.hexdigest(), got

    def _request(self, method, key, query, body, headers, bucket_level, answer=None, sink=None):
        host, path = self._target('' if bucket_level else key)
        query = sorted((query or {}).items())
        canonical_query = '&'.join('%s=%s' % (_quote(k, ''), _quote(str(v), '')) for k, v in query)
        now = dt.datetime.now(dt.timezone.utc)
        stamp, day = now.strftime('%Y%m%dT%H%M%SZ'), now.strftime('%Y%m%d')
        # A packet file (packet_seal.FileBody) is signed with its digest and sent from disk in blocks.
        streamed = hasattr(body, 'reader')
        payload = (body.sha256 if streamed else hashlib.sha256(body).hexdigest()) if body else EMPTY
        hdrs = {'host': host, 'x-amz-content-sha256': payload, 'x-amz-date': stamp}
        hdrs.update({k.lower(): v for k, v in (headers or {}).items()})
        signed = ';'.join(sorted(hdrs))
        canonical = '\n'.join([method, path, canonical_query,
                               ''.join('%s:%s\n' % (k, str(hdrs[k]).strip()) for k in sorted(hdrs)), signed, payload])
        scope = '%s/%s/s3/aws4_request' % (day, self.region)
        to_sign = '\n'.join(['AWS4-HMAC-SHA256', stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
        key_ = _sign(_sign(_sign(_sign(('AWS4' + self.secret_key).encode(), day), self.region), 's3'), 'aws4_request')
        signature = hmac.new(key_, to_sign.encode(), hashlib.sha256).hexdigest()
        hdrs['authorization'] = 'AWS4-HMAC-SHA256 Credential=%s/%s, SignedHeaders=%s, Signature=%s' % (
            self.access_key, scope, signed, signature)
        url = '%s://%s%s%s' % (self.scheme, host, path, '?' + canonical_query if canonical_query else '')
        data = (body.reader() if streamed else body) if method in ('PUT', 'POST') else None
        sent_headers = {k: v for k, v in hdrs.items() if k != 'host'}
        if streamed and data is not None:
            sent_headers['content-length'] = str(len(body))
        req = urllib.request.Request(url, data=data, method=method, headers=sent_headers)
        try:
            with self.opener(req, timeout=self.timeout) as response:
                if answer is not None:   # the status and headers, kept even when the body is cut short
                    answer.update({k.lower(): v for k, v in (getattr(response, 'headers', None) or {}).items()})
                    answer['status'] = response.status
                if sink is None:
                    return response.status, response.read()
                # Read in blocks into `sink`; a body that ends before its Content-Length is a cut read.
                while chunk := response.read(1 << 20):
                    sink(chunk)
                if getattr(response, 'length', None):
                    raise http.client.IncompleteRead(b'', response.length)
                return response.status, b''
        except urllib.error.HTTPError as error:
            raw = error.read()
            code = ''
            try:
                code = ET.fromstring(raw).findtext('Code') or ''
            except ET.ParseError:
                pass
            raise StoreError(error.code, code, raw[:300].decode(errors='replace')) from None

    # objects
    def put(self, key, body, content_type='application/octet-stream'):
        self.request('PUT', key, body=body, headers={'content-type': content_type, 'x-amz-acl': 'private'})

    def get(self, key):
        return self.request('GET', key)[1]

    def digest(self, key):
        """(sha256, bytes) of one object, read in blocks: a large object is never held whole."""
        h, size = hashlib.sha256(), [0]
        def sink(chunk):
            h.update(chunk)
            size[0] += len(chunk)
        self._request('GET', key, None, b'', None, False, sink=sink)
        return h.hexdigest(), size[0]

    def delete(self, key):
        self.request('DELETE', key)

    def list(self, prefix=''):
        """[{key, bytes, etag}] for every object under the prefix (ListObjectsV2, all pages)."""
        out, token = [], None
        while True:
            query = {'list-type': '2', 'prefix': prefix}
            if token:
                query['continuation-token'] = token
            _, raw = self.request('GET', query=query, bucket_level=True)
            root = ET.fromstring(raw)
            for item in root.iter(NS + 'Contents'):
                out.append({'key': item.findtext(NS + 'Key'), 'bytes': int(item.findtext(NS + 'Size') or 0),
                            'etag': (item.findtext(NS + 'ETag') or '').strip('"')})
            if root.findtext(NS + 'IsTruncated') != 'true':
                return out
            token = root.findtext(NS + 'NextContinuationToken')

    # bucket
    def bucket_exists(self):
        try:
            self.request('HEAD', bucket_level=True)
            return True
        except StoreError as error:
            if error.status == 404:
                return False
            raise

    def create_bucket(self):
        self.request('PUT', bucket_level=True, headers={'x-amz-acl': 'private'})

    def delete_bucket(self):
        """The bucket must be empty (Spaces API, documented); a non-empty bucket raises BucketNotEmpty."""
        self.request('DELETE', bucket_level=True)
