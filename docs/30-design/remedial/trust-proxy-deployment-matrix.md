# `TRUST_PROXY` deployment matrix

*Contributor-facing reference. Current state as of 2026-12-21. Code anchor: cgm-remote-monitor dev
`813db2c64` (#9016 merged as `87a0c701f`), plus `434237e4c` on `claude/client-header-followup-20261221`
(not pushed); files `lib/server/client-ip.js`,
`lib/authorization/delaylist.js`, `lib/server/serve/peer-trust.js`, `lib/server/tenant-app/environment.js`.*

**Status.**

| What | Status |
|---|---|
| `TRUST_PROXY` unset (legacy), `false`, hop count, `true`, address list, port stripping | **released** in 15.0.9 (2026-10-21) |
| `TRUST_PROXY=private`, `TRUST_PROXY_CLIENT_HEADER`, the unset-mode observation notice, link-local and CGNAT in `private` | **merged** in `dev` for 16.0.0 (#9016, 2026-12-18) |
| `TRUST_PROXY=legacy` (the unset rule chosen explicitly, no notice; refused by multitenant roles), the private-peer notice announcing the change, the startup line naming the header only when it is read | **fixed** on `claude/client-header-followup-20261221` for 16.0.0; not pushed |
| The default with `TRUST_PROXY` unset | **Decided** (maintainer, 2026-12-21): unset keeps the legacy rule in 16.0.0. In the release after 16.0.0, a request whose peer is in the `private` ranges resolves as `private` does; a request from any other peer keeps the legacy rule; https detection is unchanged. `legacy` keeps today's rule for every peer. Not yet built. Before it ships: a one-request probe on Heroku, Render, Railway, Fly, Azure and Cloud Run, recording the peer address and forwarded headers |

Operator-facing versions: the cgm-remote-monitor proxy guide `docs/proposals/trusted-proxy-migration.md`,
the README `TRUST_PROXY` and `TRUST_PROXY_CLIENT_HEADER` entries, and `docs/upgrade-to-v16.md` ("Check
sign-ins behind a proxy").

## 1. Start here: which value

`TRUST_PROXY` tells Nightscout which connecting peers are proxies it may believe. It decides the client
address used for the failed-login delay, the "Failed authentication" notification and the status rate limit,
and whether a forwarded `X-Forwarded-Proto: https` counts (the https redirect).

**Start with `TRUST_PROXY=private`.** It trusts proxies on networks the internet does not route to and needs
no hop count. A caller on the public internet can never choose its address under it. When it is wrong for a
deployment, it fails towards a shared address (availability), not towards a caller-chosen one (exposure).
Then check the result with the one-request check (§1.1).

| Your setup | Value | Why | How to check |
|---|---|---|---|
| **Proxies on a private network**: nginx, Caddy, Traefik, HAProxy or Apache on the same host or compose network; Cloudflare Tunnel; a cloud load balancer that connects from a private address (AWS ALB in `append` mode, DOKS ingress) | **`private`** | Trusts loopback, RFC 1918, IPv6 ULA, link-local and CGNAT peers and walks `X-Forwarded-For` right to left past them. One, two or three private hops resolve the same way | One-request check. nginx must set `X-Forwarded-For` (§6, B6) |
| A proxy that connects from a **public** address (Cloudflare proxy to an open origin, a public load balancer) | **`private,<its addresses or CIDRs>`**, or its addresses alone | `private` alone does not trust a public peer: every client resolves to the proxy's address | One-request check; keep the list current with the provider's published ranges |
| A platform that writes the client into **its own header** and replaces a caller's copy (§4) | **`TRUST_PROXY_CLIENT_HEADER=<name>`**, with `private` (implied when `TRUST_PROXY` is unset) or the value the platform's router needs | The header is read first, from a trusted peer only. Fixes a router that writes its own address into `X-Forwarded-For` | Send a forged copy of the header; it must not be the address Nightscout shows |
| A platform whose hop count is **documented**, and `private` is unknown or fails there (Heroku `1`, Koyeb `1`, Fly.io `2`, Cloud Run `1`/`2`, Azure Container Apps `1`) | **the hop count** | Counts the proxies between Nightscout and the first one that adds the real client | Smallest value that passes the one-request check |
| **Nothing in front of Nightscout**: Nightscout terminates TLS itself, or a test or LAN setup on plain HTTP | **`false`** | The peer is the client; forwarded headers are ignored | Notification shows the caller's own address |
| A managed Nightscout provider | the provider's | The site owner does not control the proxy | Ask the provider |

Never use `true` unless the outermost proxy is known to replace `X-Forwarded-For`: it believes the left-most
entry. A hop count larger than the real one also believes a caller's entry, and passes a simple phone test.

### 1.1 The one-request check

From a phone on mobile data (Wi-Fi off), sign in once with a deliberately wrong API secret. Then sign in
correctly on another device and open the admin notifications. The "Failed authentication" message reads `A
device at IP address %1 attempted authenticating with Nightscout with wrong credentials. …`; `%1` is the
resolved address. It must equal the phone's public address as a "what is my IP" page on that phone shows it.

- A private (`10.`, `172.16–31.`, `192.168.`, `100.64–127.`, `169.254.`) or provider address: the setting
  collapses clients to a proxy. Under `private`, list the proxy or use the platform's client header; under a
  hop count, raise it by one.
- With a hop count, start at `1` and increase only while the address shown is a provider's or a private one:
  a too-large count passes this test too.
- To check a client header, repeat the request with the header set to an address you choose. If Nightscout
  shows that address, the platform passes the caller's copy through and the header must not be used.
- The check itself puts one `AUTH_FAIL_DELAY` on the phone's address and on the wrong secret.

**Undo for every value:** remove `TRUST_PROXY` (or set it empty) and restart. That restores the behaviour of
every earlier release, including https detection behind any proxy.

## 2. What each value does

"Peer" is the address of the TCP connection Nightscout accepted; "chain" is the `X-Forwarded-For` list, left
to right. One policy, compiled from `TRUST_PROXY` in `client-ip.js`, serves every consumer: Express (`trust
proxy`: https detection, hostname), authorization, API v3, the alarm, storage and main sockets, notifications
and the status rate limit. Values are case-insensitive for `true`, `private` and `legacy`.

| `TRUST_PROXY` | Client address | `X-Forwarded-Proto` believed | Startup log (once) |
|---|---|---|---|
| unset / empty (legacy) | From forwarding headers any caller can set, by the `forwarded-for` package as on every earlier release: `Fastly-Client-IP`, `X-Forwarded-For`, `Z-Forwarded-For`, `Forwarded` (bare address), `X-Real-IP`; first family present wins, its first entry is the client | from any peer | warning: `SECURITY: TRUST_PROXY is not set. Forwarded client addresses are unverified. …`; plus the observation notice below |
| `legacy` (on the follow-up branch for 16.0.0) | As unset, for every peer, including after the default changes | as unset | warning: `SECURITY: TRUST_PROXY=legacy keeps the rule used when TRUST_PROXY is unset. …`; no later notices. Multitenant roles refuse it |
| `false` | The peer. Behind a proxy, every client shares the proxy's address | never; only a TLS socket is https | info: `… as resolved through TRUST_PROXY=false.` |
| `private` (may be listed with addresses, `private,203.0.113.7`) | Walks the chain right to left past peers in loopback (127/8, ::1), RFC 1918 (10/8, 172.16/12, 192.168/16), IPv6 ULA fc00::/7, link-local (169.254/16, fe80::/10), CGNAT 100.64/10 and any listed address; the first address outside them. A public peer is not trusted: the address is the peer | only from a trusted peer | info: `… as resolved through TRUST_PROXY=private: proxies on loopback and private networks are trusted, and the address is the right-most X-Forwarded-For entry outside them. Every host on those networks can act as a proxy.` |
| address / CIDR list | Walks right to left past listed addresses; the first unlisted one. If the peer is not listed, the peer | only when the peer is listed | info: `… as resolved through TRUST_PROXY=<value>.` |
| `n` (1, 2, …) | The chain entry added by the proxy `n` hops away. If the chain is shorter than `n`, the left-most entry, which the caller may have supplied | yes | info: `… TRUST_PROXY=1: the X-Forwarded-For entry added by the proxy 1 hop from Nightscout.` |
| `true` | The left-most chain entry | yes | warning: `SECURITY: … TRUST_PROXY=true trusts every proxy hop, so that address is the left-most X-Forwarded-For entry. …` |
| anything else: `0`, negative, fraction, a hop count mixed with addresses or with `private`, `loopback`/`linklocal`/`uniquelocal`, `internal`, a malformed entry | Nightscout does not start: `TRUST_PROXY must be false, true, legacy, a whole number of proxy hops (1 or more), or a comma-separated list of proxy IP addresses or CIDRs, which may include private`, plus the specific problem | — | — |

Properties every row depends on:

- **The explicit modes read only `X-Forwarded-For`**, plus the client header when one is configured. The
  unset mode's other header families are never read by them.
- **A numeric port is removed** from an `X-Forwarded-For` entry and from the client header's value
  (`address:port`, `[v6]:port`, `[v6]`); other malformed entries fall back to the peer. This is what makes
  Azure App Service's `address:port` entries usable.
- **Too many hops fails towards the caller's claim, and looks correct in a simple test.** A client that sends
  no chain still resolves to itself; a client that sends one has its own left-hand entry believed.
- **Too few hops fails towards a shared address.** Every client gets a proxy's address and shares one delay.
- **A hop count trusts whatever connects.** If the origin is reachable without the proxy (a home server's port
  also open to the internet, a CDN origin not firewalled to the CDN), a direct caller counts as hop 1. A list,
  `private`, or a firewall closes that.
- **A trusted set that misses the real proxy disables https detection.** If the peer is not trusted (a list
  without the proxy's address; `private` behind a public proxy that connects straight to Nightscout; `false`
  behind any proxy), a forwarded `https` is ignored. With `INSECURE_USE_HTTP=false` (the default) and TLS
  ended at the proxy, that is a redirect loop. Reproduced for the list case; read-derived for `private`.

### 2.1 `TRUST_PROXY_CLIENT_HEADER`

Names one header (an HTTP token, case-insensitive) that a platform sets to the client address.

- **Read first**, but only when the request's immediate peer is trusted under `TRUST_PROXY`, and only when the
  header holds exactly one valid address (port stripped). A list, a repeated header (Node joins repeats with
  commas), an invalid value or an untrusted peer falls back to the `X-Forwarded-For` resolution, never to a
  caller-chosen address.
- **With `TRUST_PROXY` unset it implies `private`**: the legacy mode trusts every caller, so the header is
  never read under it. The startup line says `TRUST_PROXY=private (implied by TRUST_PROXY_CLIENT_HEADER)`.
- **With `TRUST_PROXY=false` or an invalid name** it is ignored, a warning is logged once
  (`TRUST_PROXY_CLIENT_HEADER is ignored: …`), and Nightscout starts.
- With a hop count or `true`, the immediate peer is always trusted, so the header is read whatever address the
  router connects from (read-derived from `fromClientHeader`).
- **Safety condition:** only where the platform *overwrites* the header on every request. A platform that
  passes a caller's copy through lets callers choose their address (reproduced, §3). Every host the
  `TRUST_PROXY` value trusts can also set it, as it can set `X-Forwarded-For`.
- Express's `req.ip` does not know the header; nothing in `lib/` reads `req.ip`, and https detection depends
  only on trust, not on the address.

### 2.2 Unset (legacy) and the observation notice

Unset keeps the resolution of every earlier release and stays the default in 16.0.0, so existing
TLS-terminating proxy setups keep working without a new variable. It does not protect the failed-login delay:
any caller sets its own address. Two additions apply only to unset:

- **Observation notice.** When the legacy answer for a request differs from what `private` would resolve,
  Nightscout logs one line per kind of difference, so at most two lines per process, never an address:
  - peer outside private networks: `TRUST_PROXY is not set: a request arrived from a peer outside loopback
    and private networks and its client address was taken from a forwarding header. With
    TRUST_PROXY=private that request would resolve to the peer itself (if it is your proxy, every client
    would share its address).`
  - private peer: `TRUST_PROXY is not set: a request from a peer on a loopback or private network resolved
    to a different client address than TRUST_PROXY=private would resolve (a forwarding header other than
    X-Forwarded-For, or an entry to the left of the first public one, was used).`
  The first kind comes from a proxy on a public address (where `private` would collapse every client to it)
  or from a public caller sending its own forwarding header; the second from a forged or LAN-side chain, or a
  header family `private` does not read. Until both kinds are seen, each request costs one extra resolution.
- **Per-peer wait.** Failures from distinct apparent clients with different credentials through the same
  transport peer add a short shared wait to later sign-ins through that peer, capped at 250 ms or
  `AUTH_FAIL_DELAY`, whichever is shorter. A single stale uploader does not trigger it.

### 2.3 Multitenant roles

- A role with a public listener **requires** `TRUST_PROXY` and refuses to start when it is unset or empty
  (`TRUST_PROXY is required for a multitenant role: …`); the legacy mode is not available to it. The client
  header does not imply `private` there.
- Roles accept `private`. The value is the role's peer predicate for tenant resolution and realtime origin
  trust (the immediate peer must be trusted), and the client-address policy.
- Roles carry `TRUST_PROXY` and `TRUST_PROXY_CLIENT_HEADER` into every tenant's environment (both classified
  `deployment`). Behind several proxies, the edge sets the header and the inner proxies pass it on.
- An invalid header name in a role warns and is ignored, as on a single site.

### 2.4 What the address is used for

- **Failed-login delay.** `AUTH_FAIL_DELAY` (ms, default `5000`). Each failed password or token check adds the
  delay to two keys: the client address and the credential tried; successive failures extend from the current
  expiry. **The wait happens before the credential is checked**: any request whose address or credential has a
  pending entry first sleeps for the longest one, including a request with the correct credential and one with
  no credential. A success clears both keys. Counters are per process.
  - Address resolved correctly: only clients that truly share a public address share a delay (one home
    network, a carrier's CGNAT address). Example: a caregiver's phone on the same Wi-Fi as an uploader still
    configured with an old `API_SECRET` waits while that uploader keeps failing. The credential key follows the
    old secret wherever the uploader connects from.
  - Address resolved to a proxy (`false` behind a proxy, too few hops, `private` behind a public proxy or a
    self-writing router): every client shares the delay, so one failing uploader slows every viewer and
    uploader.
  - Unset: the address comes from headers any caller sets, so the delay does not stop guessing.
- **"Failed authentication" admin notification** shows the resolved address (the one-request check uses it).
- **`STATUS_REQUEST_LIMIT`** (default 600 per minute per client address, IPv6 /56) is keyed on the same
  address; a collapse puts every client in one allowance.
- **Not affected:** the API v2 token-exchange limit (`/api/v2/authorization/request/:token`) is keyed on the
  raw socket peer by design, so behind any proxy it is one bucket per proxy address under every setting.
- **Sockets** resolve the handshake through the same policy; a wrong-secret `authorize` feeds the same delay.
  Measured 2026-09-30 for the explicit modes (four auth_request-chain topologies, polling, polling then upgrade,
  websocket only): the socket's address matched the HTTP one in every cell. `private` and the client header on
  socket handshakes are covered by unit tests, not the lab. Every hop's idle timeout, and any load balancer's,
  must sit well above socket.io's 25 s ping: below it, an idle socket dropped every cycle in the lab; 60 s held.

## 3. What `private` guarantees and where it fails

Lab evidence: **reproduced** 2026-12-18 in a proxy-trust lab with clients on 203.0.113.0/24 standing in for
the internet, proxies dual-homed, Nightscout on a private network; HTTP only. Run on the prototype commit
before link-local and CGNAT were added and before an unusable client header changed from a boot refusal to a
warning; neither change touches the cells below (clients are TEST-NET, not CGNAT). The earlier 2026-09-24 lab
cannot measure `private`: its clients sit on 172.31.66.0/24, which is RFC 1918.

**Guarantee.** A caller on the public internet can never choose its address. Nightscout believes a chain only
from a private peer, and the right-to-left walk stops at the first public entry, the one the last trusted proxy
wrote. No hop count is needed.
- Reproduced: a forged chain was not believed through nginx append, nginx replace, two nginx hops, Caddy,
  Traefik, HAProxy `option forwardfor`, or the PROXY-protocol load-balancer chain (7 of 7), nor from a direct
  public caller. Under unset, the same forged chain was believed through nginx append, two hops, HAProxy, the
  PROXY-protocol chain, a direct public caller, a public proxy, a LAN caller and a sibling container.

**Availability failures (collapse, not exposure).** Every client resolves to one address and shares one delay,
the bystander effect `false` has behind a proxy.
- A proxy that connects from a public address (Cloudflare to an open origin; DO load balancer with the
  Droplet's private interface disabled; possibly some managed routers): nothing is trusted. Reproduced: every
  client got the proxy's address, and `private,<proxy address>` resolved each client. If that proxy ends TLS
  and connects straight to Nightscout, https is also not detected (§2).
- A router at a private address that writes its own address into `X-Forwarded-For` instead of the client's
  (DO App Platform, per its support doc). Reproduced: every client got the router's address; the client header
  resolved each client. `private` cannot detect this case; the observation notice does not flag it either,
  because the legacy answer is the same router address.
- Docker port publishing that hides the client (userland proxy, rootless Docker): the proxy sees the Docker
  gateway for everyone. Not fixable with `TRUST_PROXY`.

**Trust-zone weakness.** Every host on those networks is trusted.
- Reproduced: a LAN caller behind the local proxy, and a sibling container on the private network connecting
  directly, each chose its own address with a forged chain. A sibling could also set the client header.
- A co-tenant pod in a shared Kubernetes cluster, a service in the same Railway project, or a dyno on a shared
  PaaS network can do the same if it can reach the site directly. A Tailscale (100.64/10) caller is inside the
  zone, as a LAN caller is.
- These are inside the network's trust zone, not something Nightscout can verify. Where that matters, use an
  address list of the proxy alone.

**Client header.** Reproduced with `TRUST_PROXY=private`: a proxy that overwrites the header resolved each
client, also against a forged copy; a proxy that passes the caller's copy through let the caller choose; a
direct public caller's header was ignored; with the header configured but absent, every cell resolved as
`private` alone.

**As a default.** Against unset, `private` removes spoofing from the internet; its regressions are
availability ones. Defaults keep working, so 16.0.0 keeps unset and adds the observation notice. `private`
becomes the default in a later major release with `legacy` as the escape hatch, once the notices from real
sites show how many would collapse.

## 4. Per-platform table

Vendor pages read 2026-09 and 2026-12-18; nothing was run against a live platform and no header was forged
on one. Confidence: **high** = the vendor's own documentation; **medium** = a vendor staff statement or
consistent measured third-party reports; **low** = one report, conflicting statements, or inference. Labels in
cells: **doc** vendor page, **comm** forum or third-party report, **inf** inferred, **unk** unknown. "Overwrite"
is the client header's safety condition. Where sources conflict the row says so and does not choose. Every
"verify" means the one-request check (§1.1) before relying on the value.

| Platform | Router connects from | `X-Forwarded-For` behaviour | Client header; overwrite | Recommended | Confidence | Sources |
|---|---|---|---|---|---|---|
| **Self-hosted nginx** (same host or compose network) | loopback or bridge address (private) | `$proxy_add_x_forwarded_for` appends; `$remote_addr` replaces; **no directive passes a caller's header through unchanged and adds nothing** | none | `private` (or `1`) **after** making nginx set `X-Forwarded-For` | high (nginx semantics; lab) | nginx `proxy_set_header`; [Ubuntu guide](https://nightscout.github.io/nightscout/ubuntu/) |
| **Self-hosted Caddy** | private | ignores the caller's chain by default and sets its own | none | `private` (or `1`; `true` also resolves but logs a warning) | high (lab) | [Caddy reverse_proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) |
| **Self-hosted Traefik**, and the shipped **docker-compose** | container address on the compose network, not stable (private) | from an untrusted peer, discards the caller's chain and appends the peer; rebuilds `X-Forwarded-Proto` | none | `private` (or `1`; do not list the container address). The compose file sets `INSECURE_USE_HTTP: 'true'`, so `false` does not loop there but collapses every client to Traefik | high (source; lab for Traefik v3.1) | [forwarded_header.go](https://raw.githubusercontent.com/traefik/traefik/master/pkg/middlewares/forwardedheaders/forwarded_header.go); [entrypoints](https://doc.traefik.io/traefik/reference/install-configuration/entrypoints/); [traefik #12001](https://github.com/traefik/traefik/issues/12001) |
| **Self-hosted Apache** (`mod_proxy_http`) | private | appends ("will contain more than one (comma-separated) value if the original request already contained one") | none | `private` (or `1`). **Does not set `X-Forwarded-Proto` by default**: add `RequestHeader set X-Forwarded-Proto "https"` or Nightscout redirects forever with `INSECURE_USE_HTTP=false` | high (doc; lab pending) | [mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html) |
| **Self-hosted HAProxy** | private | `option forwardfor` appends (lab); `if-none` keeps a caller's header instead | none | `private` (or `1`); never with `if-none` | high for `forwardfor` (lab); medium for `if-none` | [HAProxy XFF tutorial](https://www.haproxy.com/documentation/haproxy-configuration-tutorials/proxying-essentials/client-ip-preservation/add-x-forward-for-header/) |
| **Heroku** (Common Runtime; Private Spaces "behave much like" it) | unk (not documented; routers not stable; Private Spaces' "stable IP addresses" are for outbound traffic) | doc: appends the address that connected to the router to the right; 1 router entry (the TLS load balancer in front is not recorded) | none | `1`; `private` unknown until measured | high for append and proto; medium for the hop count | [HTTP routing](https://devcenter.heroku.com/articles/http-routing); [routing in Private Spaces](https://devcenter.heroku.com/articles/routing-in-private-spaces) |
| **Railway** | 100.64/10 (comm; also "100.0.0.0/8"); "not a stable range", no documented ranges | **conflicting**: newest reply (moderator account, 2026-09-29) says the edge **overwrites** `X-Forwarded-For`; earlier staff said both "appends" (2026-03-09) and "strip"; 2024 staff: the rightmost value is trustworthy. A Fastly CDN path may add a hop | `X-Real-IP`, overwritten at the edge (comm, 2026-09-29); on the CDN path it carries the CDN edge (staff, known bug); `Fastly-Client-IP` on the CDN path | `private` + `TRUST_PROXY_CLIENT_HEADER=X-Real-IP`, verify; or `1`, verify. Services in the same project reach the port directly over `*.railway.internal` or a TCP proxy and can send their own headers (comm) | low | [edge networking](https://docs.railway.com/networking/edge-networking); [2026-09-29 reply](https://station.railway.com/questions/which-client-address-headers-does-the-ra-fb9e36d7); [staff 2026-03-09](https://station.railway.com/questions/which-header-should-i-rely-on-for-real-c-d78a6f96); [conflicting thread](https://station.railway.com/questions/security-critical-questions-on-edge-prox-8fddd775); [2024 thread](https://station.railway.com/questions/edge-proxy-x-forwarded-for-and-x-real-ip-c5a50049); [chain shape](https://station.railway.com/questions/x-forwarded-for-and-x-real-ip-127-0-0-1-dc17c205) |
| **Render** | unk (not published) | **conflicting**: staff 2021 "we set the first IP in the list to the real client IP"; a user in the same thread: Render "only appends". A measured 2026-09 third-party report: visitor, a Cloudflare edge, a Render-internal address; one trusted hop resolved every visitor to the internal address | none documented | `3`, verify; or a list of private ranges plus Cloudflare's published ranges (`private,<Cloudflare ranges>`), if the peer is private. `private` alone fails (inf: the public Cloudflare entry precedes Render's). Same-region services of one account share a private network (doc) | low | [web services](https://render.com/docs/web-services); [feedback thread](https://feedback.render.com/features/p/send-the-correct-x-forwarded-for); [measured report](https://github.com/Het415/listinglens/pull/10) |
| **Fly.io** | unk (6PN, IPv6 ULA, comm) | doc: the rightmost entry "will be a shared or dedicated IP address assigned to your app" (public); the header "must be treated with caution to avoid spoofing". Community 2022: `2` "seemed effective" | `Fly-Client-IP` = client as Fly Proxy sees it; overwrite **not documented** | `2`; or `private` + `Fly-Client-IP` after the forged-header check. `private` alone stops at the app's own Fly address and collapses | medium (2 hops documented; header overwrite unknown) | [request headers](https://docs.fly.io/networking/request-headers/); [trust-proxy thread](https://community.fly.io/t/recommended-setting-for-trust-proxy-on-express/6346); [proxy-only reachability](https://community.fly.io/t/how-to-retreive-the-real-ip-address-of-an-http-request-with-v2-app-with-http-service-configuration/12095) |
| **Koyeb** | unk | doc: appends the connecting address; "the last IP of the x-forwarded-for is the only IP we can certify as valid" | none | `1` | medium | [edge network](https://www.koyeb.com/docs/reference/edge-network) |
| **Northflank** | unk | doc: "preserves existing entries and appends the connecting client's IP to the end" | `X-Envoy-External-Address`; **overwrite documented** ("replaces any value sent by the client") for public requests only, not for internal or VPC requests | `1`, verify; or `private` + `X-Envoy-External-Address` once the router address is known to be private. Same-project services reach the app by default | low (router address); high (header on the public path) | [networking](https://northflank.com/docs/v1/application/network/networking-on-northflank) |
| **DigitalOcean App Platform** | unk | **conflicting**: DO support doc says `X-Forwarded-For` carries "the IP address of the DigitalOcean ingress server"; a 2021 user test saw the client | `do-connecting-ip` (doc: the client's address); overwrite **not documented**; users report a Cloudflare/DO address when Cloudflare is in front | `1` + `TRUST_PROXY_CLIENT_HEADER=do-connecting-ip` after the forged-header check: `1` trusts the router whatever address it connects from, which DO does not document (`private` would read the header only from a private router). No reliable value without the header | low | [DO support](https://docs.digitalocean.com/support/where-can-i-find-the-client-ip-address-of-a-request-connecting-to-my-app/); [community 2021](https://www.digitalocean.com/community/questions/client-ip-on-app-platform) |
| **DigitalOcean Load Balancer / DOKS** | VPC address, **or the Droplet's public address when its private interface is disabled** (doc); "may change at any time" | see §5 | none | §5; `private` only with the private interface on | high (§5) | §5 |
| **Azure App Service** | 169.254/16 (comm, one article, Linux) | append vs replace **not documented**; the client is sent as `address:port` (reported 2017, measured 2026-09-22) | `X-Client-IP` / `X-Azure-ClientIP` reported; overwrite unk | `1` (Microsoft's own Express example), or `private` (link-local is included); verify. Ports are stripped | medium (port suffix: two reports, one measured) | [Node on App Service](https://learn.microsoft.com/en-us/azure/app-service/configure-language-nodejs); [inbound/outbound IPs](https://learn.microsoft.com/en-us/azure/app-service/overview-inbound-outbound-ips); [request-ip #29](https://github.com/pbojinov/request-ip/issues/29); [measured PR](https://github.com/pepti/hallismiley/pull/166) |
| **Azure Container Apps** | unk (Envoy) | doc: "If specified in initial request, it is appended to. Only the rightmost IP is provided by Azure Container Apps." | none for the client; `X-Forwarded-Proto` doc overwritten | `1` | high | [ingress overview](https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview) |
| **Google Cloud Run** (run.app) | unk (socket address "internal", comm) | comm: caller values kept, client appended last; not in the container contract | none | `1` | medium (community only) | [container contract](https://docs.cloud.google.com/run/docs/container-contract); [forum](https://discuss.google.dev/t/cloud-run-which-client-ip-can-i-safely-use-for-rate-limiting/409611); [PR](https://github.com/UofUEpiBio/doim-explorer/pull/2) |
| **Cloud Run behind a global external Application Load Balancer** | not applicable (GFE ranges do not apply to serverless) | doc: the LB appends two entries, the client then its own address, after any caller value | none | `2` | medium (LB documented; the Cloud Run hop after it inferred) | [ALB overview](https://docs.cloud.google.com/load-balancing/docs/https); [regional LB report](https://discuss.google.dev/t/http-x-forwarded-for-only-pass-the-real-client-ip-if-the-load-balancer-is-global-cloud-run/98724) |
| **AWS Application Load Balancer** | private (doc: targets are reached on private addresses) | doc: `routing.http.xff_header_processing.mode` `append` (default) adds the client to the right; `preserve` adds nothing; `remove` | none | `private` or `1`, with `append` only; neither with `preserve` | high | [X-Forwarded headers](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html); [how ELB works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works) |
| **AWS App Runner** (closed to new customers) | unk | doc: source preserved in `X-Forwarded-For`; append vs replace not stated; a private endpoint gives false values | none | `1`, verify | low | [incoming traffic](https://docs.aws.amazon.com/apprunner/latest/dg/network-incoming.html) |
| **Cloudflare proxy** (orange cloud) | **public**, published ranges | doc: appends the connecting address to any existing chain; sets `X-Forwarded-Proto`; strips `X-Real-IP` | `CF-Connecting-IP`; `True-Client-IP` on Enterprise; caller-copy overwrite **not stated** for ordinary requests | Cloudflare → nginx → Nightscout: `2`, or `private,<Cloudflare ranges>`. Cloudflare → Nightscout: `<Cloudflare ranges>` (with `private` if other proxies are local). `CF-Connecting-IP` only after the forged-header check, and only with the ranges listed (never read from an untrusted peer). `private` alone collapses every client to Cloudflare edge addresses. A hop count is safe only if the origin accepts Cloudflare alone | high (behaviour); low (header overwrite) | [HTTP headers](https://developers.cloudflare.com/fundamentals/reference/http-headers/); [IP ranges](https://www.cloudflare.com/ips/) |
| **Cloudflare Tunnel** (`cloudflared`) | local (inf: `cloudflared` runs beside the origin) | visitor appended at the right of any caller chain (an open bug asks for the opposite order) | `CF-Connecting-IP` | `private` (inf); or `1` (tunnel straight to Nightscout) / `2` (one local proxy between) | medium (hop); low (`private`, proto) | [cloudflared #1426](https://github.com/cloudflare/cloudflared/issues/1426); [cloudflared #1245](https://github.com/cloudflare/cloudflared/issues/1245); [connect networks](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) |
| **Tailscale Funnel / Serve** | local (doc: backend proxied at `http://127.0.0.1:<port>`) | unk (not mentioned) | none for the client; Serve strips spoofed identity headers | `private`, verify. The tailnet (100.64/10) is inside `private` | low | [Serve](https://tailscale.com/kb/1312/serve) |
| **Kubernetes ingress-nginx** (and Traefik) | pod address, private, not stable | default `use-forwarded-headers: false`: replaces a caller's chain; `compute-full-forwarded-for: true` appends | none | `private` or `1`, only if the ingress sees real clients (PROXY protocol, or a source-preserving LB). Under `private` every pod in the cluster is trusted. Do not infer a CIDR from a pod list. **ingress-nginx retired March 2026** (no further security fixes) | high | [ingress-nginx ConfigMap](https://kubernetes.github.io/ingress-nginx/user-guide/nginx-configuration/configmap/); [retirement](https://www.kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/) |
| **Managed Nightscout provider** | the provider's | the provider's | the provider's | **Ask the provider**; the site owner does not control the proxy | — | — |

Platforms not researched: Vercel and Netlify (serverless functions, not a long-running Node server).

## 5. DigitalOcean Load Balancer and DOKS

Sources: [DOKS load balancer settings](https://docs.digitalocean.com/products/kubernetes/how-to/configure-load-balancers/),
[LB features](https://docs.digitalocean.com/products/networking/load-balancers/details/features/),
[CCM annotations](https://raw.githubusercontent.com/digitalocean/digitalocean-cloud-controller-manager/master/docs/controllers/services/annotations.md),
[PROXY with ingress-nginx](https://docs.digitalocean.com/support/how-do-i-enable-proxy-protocol-when-my-load-balancer-sends-requests-to-the-nginx-ingress-controller/),
[unhealthy after enabling PROXY](https://docs.digitalocean.com/support/why-did-all-of-my-backend-droplets-become-unhealthy-when-i-enabled-proxy-protocol-on-my-load-balancer/).

Established (vendor documentation, high unless marked):

- DO load balancers "terminate client connection requests with proxy", so `externalTrafficPolicy: Local` does
  not preserve the client source address on the regional HTTP load balancer.
- The default DOKS Service protocol (`do-loadbalancer-protocol`) is `tcp`.
- The load balancer adds `X-Forwarded-For`, `X-Forwarded-Proto` and `X-Forwarded-Port` only "when the entry and
  target protocols are HTTP, or HTTPS with a certificate (not passthrough)". In TCP mode and with TLS
  passthrough it adds no headers, so **in TCP mode with PROXY protocol the client travels only in the PROXY
  header** (follows: a TCP-mode proxy cannot inject HTTP headers).
- PROXY protocol v1 only, on regional HTTP load balancers. Network load balancers preserve the client source
  address instead.
- In HTTP/HTTPS mode, whether the load balancer appends to or replaces a caller's `X-Forwarded-For` is **not
  documented** (forum threads show `client, 10.x`).
- The load balancer connects to Droplets over the VPC, **or over the Droplet's public address when its private
  interface is disabled**; backend source addresses "may change at any time and should not be used to
  configure firewalls", so an address list for the load balancer is not feasible. `private` holds only with the
  private interface on.
- With PROXY protocol, in-cluster requests to the load balancer's address can bypass it (kube-proxy);
  `do-loadbalancer-hostname` is the documented workaround.

| Mode | What reaches Nightscout | `TRUST_PROXY` | Lab |
|---|---|---|---|
| TCP + PROXY protocol, ingress-nginx `use-proxy-protocol: "true"` (default `use-forwarded-headers: false`) | ingress-nginx takes the client from the PROXY header and sends a chain with only that client; peer = ingress pod | `private`, or `1` | Rule measured: an nginx stream front with `proxy_protocol on` is not an `X-Forwarded-For` hop; count only the appending HTTP proxies after it. `private` reproduced on the chain in the next row |
| Same, with further proxies between ingress and Nightscout, each appending | chain grows by one per appending hop | `private`, or `1` + number of appending hops after the ingress | Lab (stream front → nginx consuming PROXY, appending → one appending nginx → Nightscout): `private` and `2` resolve the client, protected; `1` the ingress address; `3` the client but not protected; `false` the inner hop; unset not protected |
| TCP, no PROXY protocol on either side | site works; the ingress sees the load balancer or node address for everyone | every value resolves a shared address; enable PROXY on both sides first | pending |
| HTTP/HTTPS mode (LB terminates TLS) → ingress-nginx default | the ingress replaces the LB's chain with the LB's address | shared address for everyone. Prefer TCP + PROXY. The alternative (`use-forwarded-headers: true` with `proxy-real-ip-cidr`) needs the LB's source range, which DO says changes | pending; LB append/replace unknown |
| HTTP/HTTPS mode → Droplet running Nightscout directly | LB-added chain; peer = LB | `private` (private interface on) or `1`, if the LB appends or replaces with the client (undocumented) | pending |
| TLS passthrough | no headers; TLS ends at the backend | TCP + PROXY rules apply | — |

**Misconfigured PROXY protocol (site down, not a `TRUST_PROXY` problem):**

| State | Observed | Symptom | Fix |
|---|---|---|---|
| LB sends PROXY, ingress not consuming it | the backend reads the PROXY line as an HTTP request and answers 400; DO: the Droplets "give a 400 response to the load balancer's health checks", the LB marks them unhealthy and stops routing. Lab (nginx stand-in): **HTTP 400**, the PROXY line logged as the request, Nightscout sees nothing | site unreachable; all backends unhealthy in the DO control panel | `use-proxy-protocol: "true"` in the ingress-nginx ConfigMap, or remove the annotation |
| ingress expects PROXY, LB not sending it | nginx rejects the connection; the error log reports a broken PROXY header (exact line: lab pending) | site unreachable; TLS or connection errors in browsers and uploaders | add `service.beta.kubernetes.io/do-loadbalancer-enable-proxy-protocol: "true"` (a string) to the ingress Service, or disable `use-proxy-protocol` |
| Both enabled, Nightscout `TRUST_PROXY=false` | peer = the hop nearest Nightscout for everyone | everyone slowed together; notification shows a pod address; redirect loop if Nightscout enforces https | `private` or `1` |

## 6. Symptoms and fixes

**(lab)** = measured on the 2026-09-24 proxy-trust lab (explicit modes) or the 2026-12-18 `private` lab;
"protected" means no caller-supplied value moved the address; **pending** = not run, expected from §2.

| # | Topology | Setting | Observed | Symptom | Fix |
|---|---|---|---|---|---|
| A1 | Nothing in front (Nightscout TLS, LAN or test http) | `false` | peer = client; protected (lab) | info line `… TRUST_PROXY=false.` | — |
| A2 | Nothing in front | unset | the client's address, but a caller-supplied value moves it (lab) | `SECURITY:` line | `false` |
| A3 | Nothing in front | `1`, `true`, or a list containing client ranges | a direct caller is treated as a proxy; its chain believed (lab, `1`) | none visible for `1` or a list; `true` logs `SECURITY:` | `false` |
| A4 | Nothing in front, callers on the LAN | `private` | LAN callers are trusted as proxies and can choose an address; internet callers cannot | none | `false` |
| B1 | One local proxy, appending or replacing (nginx, Apache, HAProxy `forwardfor`, Caddy, Traefik) | `private` or `1` | client; protected (lab, all but Apache) | notification shows the phone's public address | — |
| B2 | One local proxy | `false` | proxy address for everyone (lab) | everyone slowed together; notification shows `127.0.0.1` or a container address; redirect loop if the proxy ends TLS and `INSECURE_USE_HTTP=false` (pending) | `private` or `1` |
| B3 | One local proxy | `2` or more | honest client correct, a caller's own left-hand entry believed (lab) | none in a phone test | `1` or `private` |
| B4 | Appending proxy | `true` | left-most = caller's claim (lab) | `SECURITY: … TRUST_PROXY=true …` | `private` or `1` |
| B5 | nginx with **no** `X-Forwarded-For` directive | `private`, `1` or a loopback list | clients that send nothing share the peer address; a caller-supplied chain passes through and is believed (pending; nginx semantics) | everyone slowed together; notification shows `127.0.0.1` | add `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;` (or `$remote_addr`) |
| B6 | Local proxy, list mode | list missing the proxy's real address (`127.0.0.1` while it connects over `::1`; a changed container address) | peer untrusted: https not detected, address = peer (reproduced for https; lab: proxy's address, protected; `::1` and IPv4-mapped peers pending) | redirect loop | `private`, or correct the list |
| B7 | Apache ending TLS | any, `INSECURE_USE_HTTP=false` | no `X-Forwarded-Proto` sent (pending) | redirect loop in every mode | `RequestHeader set X-Forwarded-Proto "https"` in the TLS virtual host |
| B8 | HAProxy `option forwardfor if-none` | any explicit | a caller's header is kept (pending) | none visible | drop `if-none` |
| C1 | Shipped docker-compose (Traefik) | `private` or `1` | client, if Traefik sees the client's address (lab: Traefik v3.1; the shipped compose file not run) | info line | — |
| C2 | docker-compose | `false` | Traefik's container address for everyone; no loop (`INSECURE_USE_HTTP: 'true'`) | notification shows a `172.x` address | `private` or `1` |
| C3 | docker-compose with port publishing that hides the client (userland proxy, rootless Docker, some IPv6 setups) | any | Docker's gateway address for everyone (pending) | notification shows the Docker gateway | fix port publishing (host networking for the proxy, or a source-preserving setup) |
| D1 | Cloudflare proxy → local nginx (appending) → Nightscout | `2`, or `private,<Cloudflare ranges>` | the entry Cloudflare added (pending) | notification shows the phone's address | — |
| D2 | same | `private` or `1` | a Cloudflare edge address, shared by many visitors (pending) | notification shows an address in Cloudflare's ranges | `2`, or list the ranges |
| D3 | same, origin also reachable without Cloudflare | `2` | a direct caller supplies both entries (pending) | none visible | firewall the origin to Cloudflare's ranges, or use the list form |
| D4 | Cloudflare → nginx **replacing** with `$remote_addr` → Nightscout | any | a Cloudflare edge address (pending) | as D2 | make nginx append, or nginx real-ip limited to Cloudflare's ranges |
| E1 | Proxy on a public address straight to Nightscout | `private` | proxy address for everyone (lab); https not detected (read-derived) | everyone slowed together; redirect loop if Nightscout enforces https | `private,<proxy addresses>` (lab: resolves each client) |
| E2 | Router at a private address writing its own address into `X-Forwarded-For` | `private` | router address for everyone (lab) | notification shows a private address | the platform's client header (lab: resolves each client) |
| E3 | Client header, platform passes a caller's copy through | header set | caller chooses its address (lab) | none visible | remove the header setting |
| F1 | Managed platform (§4) | the §4 value | client | one-request check passes | — |
| F2 | Managed platform | too small a count, or `private` behind a public or self-writing router | provider or CDN address for everyone | notification shows a private or provider address | §1.1 |
| F3 | Managed platform | `false` | provider address for everyone | redirect loop (every listed platform ends TLS) | §4 value |
| F4 | Azure App Service | `1` or `private` | client; port removed (lab: `address:port` front end resolved with `1` and with a list; not measured on Azure) | check passes | — |
| any | any | typo in the variable name, value not saved, not restarted, `.env` not passed to the container | unset behaviour | `SECURITY:` line still logged | set it where Nightscout reads it (Azure's `CUSTOMCONNSTR_TRUST_PROXY` also works) and restart |
| any | any | invalid `TRUST_PROXY` | Nightscout exits at startup | `TRUST_PROXY must be false, true, …` | correct or remove the value |
| any | any | invalid client header name, or the header with `false` | header ignored, Nightscout starts | `TRUST_PROXY_CLIENT_HEADER is ignored: …` warning | correct the name, or set `TRUST_PROXY` |

## 7. Evidence and sources

**Code** at the anchor commit: `lib/server/client-ip.js` (policy, client header, observation notice),
`lib/authorization/delaylist.js` (startup lines, per-peer wait), `lib/server/serve/peer-trust.js`
(multitenant requirement), `lib/server/tenant-app/environment.js` (tenant carry-over),
`tests/client-ip.test.js` (link-local and CGNAT pinned as private; refused aliases, `internal`, hop count with
`private`).

**Labs**

- 2026-09-24, explicit modes ([lab README](../../../tools/lab/proxy-trust/README.md), results in
  `tools/lab/proxy-trust/results/`): nginx append and replace, two nginx hops, Caddy 2.8, Traefik v3.1, HAProxy
  3.0 `option forwardfor`, nginx ending TLS, a PROXY-protocol chain, and an `address:port` front end. Unset
  was not protected on all nine topologies across every header family the unset mode reads; the right explicit
  value was protected on all nine. A replacing proxy does not make unset protected. TLS ending at the proxy:
  200 under unset and `1`; the plain-HTTP control redirects (307).
- 2026-09-30, sockets ([README-ws](../../../tools/lab/proxy-trust/README-ws.md)): socket addresses matched
  HTTP in every topology, setting and transport.
- 2026-12-18, `private` and the client header (§3): clients on 203.0.113.0/24, HTTP only. Raw results,
  images and logs are retained locally as `trust-proxy-private-20261218`.

**Not run:** Apache (B1, B7); HAProxy `if-none`; nginx with no `X-Forwarded-For` directive (B5); list mode with
`::1` and IPv4-mapped peers; the shipped docker-compose file and Docker port publishing (C1, C3); Cloudflare
rows (D1–D4, modelled as an appending front if run); §5's ingress straight to Nightscout, TCP without PROXY,
HTTP/HTTPS LB modes and the PROXY-mismatch log line; `false` behind a TLS proxy with
`INSECURE_USE_HTTP=false`; `private` with sockets, IPv6 peers, a TLS front end or the alarm socket (unit tests
cover ::1, ULA, IPv4-mapped peers and both socket transports).

**Known wrong elsewhere**

- `nightscout.github.io` Ubuntu guide nginx block (as read 2026-09): sets `Host`, `Upgrade`, `Connection`,
  `X-Forwarded-Proto` and no `X-Forwarded-For`; with it any explicit value, including `private`, believes a
  caller-supplied chain (B5).

**General:** [Express behind proxies](https://expressjs.com/en/guide/behind-proxies/),
[MDN X-Forwarded-For](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Forwarded-For). Per-platform
sources are in §4 and §5.
