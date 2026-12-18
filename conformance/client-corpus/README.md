# Client corpus

What Nightscout clients send and rely on, one record per client, collection and use, each with
source `file:line` at a pinned commit. It is the reference named by the
[client-corpus-reference](../../docs/30-design/tenancy/multitenancy-decisions.md#client-corpus-reference)
decision: behaviour inside the corpus matches single site in both modes; behaviour outside it is
unspecified. It also carries the write shapes that
[declared-types-trusted](../../docs/30-design/tenancy/multitenancy-decisions.md#declared-types-trusted)
relies on (which fields each client writes, and as what type).

Files: `corpus.yaml` (the data), `../../tools/client-corpus/validate.py` (the checker).
Status of every claim: `read-derived` (a source line was read at the pinned commit; nothing was run
against a server). The validator re-reads each cited line from its pinned commit.

## Consolidates

| source | what it contributes |
|---|---|
| [v1 operator census](../../docs/60-research/tenancy/v1-operator-census-2026-09-14.md), `reports/v1-query-census/sites.tsv` | the 14-project grep census; used directly for the five census-only clients |
| `reports/consumer-impact-15.0.9/clients/*` | per-client read of count, filter, id, edit, profile, v3 and socket use; the starting point for most records, re-located in source |
| [storage volume brief](../../docs/archive/tenancy/storage-volume-from-scratch-brief-2026-11-25.md) section 6 | the history-depth and edit-age claims; checked below |
| client sources under `externals/` | the evidence lines |

## Record shape

```yaml
- id: trio-entries-sgv-follow          # unique
  client: trio                         # a clients[].id
  collection: entries                  # entries | treatments | devicestatus | profile | food | activity | settings | unspecified
  transport: v1                        # v1 | v3 | socket | internal (Nightscout's own data loader)
  operations: [read, filter]           # read filter sort write edit delete history
  endpoint: GET /api/v1/entries/sgv.json
  filter: [{field: dateString, op: $gte, value_type: string-iso8601-fractional-Z}]   # equality is `eq (bare)` or `$eq`
  sort: [{field: date, dir: desc}]
  limit: {param: count, value: "1600 (literal)"}
  span: since last reading             # typical time span, as read
  write_fields: {sgv: integer, ...}    # writes: field -> type the client sends
  nonscalar_writes: [openaps, pump]    # write fields that are objects or arrays
  evidence:                            # at least one
    - {repo: Trio, commit: <40 hex>, path: ..., lines: "74", match: "text expected on that line"}
  basis: read-derived                  # or reproduced
```

`census-only` clients carry the census rows (`sites.tsv` line numbers) as evidence and record
field and operator only; the census does not record collection, value type or span.

## Adding a client use

1. Find the line in the client source at a commit you can name. Quote it, do not paraphrase.
2. Add a record to `corpus.yaml` (and a `clients` entry with a 40-hex pin if the client is new).
   `lines` is the cited line or `a-b`; `match` is text that must appear on those lines.
3. For a write, list every field the client sends and its type; put objects and arrays in
   `nonscalar_writes`. State a type you did not read as unverified in `notes`.
4. `python3 tools/client-corpus/validate.py --update-readme`, then
   `python3 tools/client-corpus/validate.py --verify --externals <path to externals>`.

`make client-corpus-check` runs the schema check and confirms this summary is current. `--verify`
needs the client checkouts, so it stays a manual step. A lane that finds a real client use outside
the corpus adds it here with file and line, then matches it.

## Where the sources disagree (measured when this was written)

- **The census operator list is not the whole v1 surface.** The census reports seven operators and
  no `$in`. xdripswift sends `find[date][$in][]` on DELETE (`NightscoutSyncManager.swift:801`,
  at most 50 values) and nightscout-connect sends `$in` and `$exists` over HTTP from its outputs
  (`lib/outputs/glooko-legacy.js:15-16`). Both are in this corpus.
- **`$regex` is never sent, but regex values are.** The Nightscout reports page sends
  `find[notes]=/.../i` and `find[eventType]=/.../i` (`lib/report/reportclient.js`), oref0 sends
  `find[enteredBy]=/openaps:\/\//`. The census counts these as equality, which is what the server
  walker turns them into.
- **The census total includes non-production rows.** 31 of the 157 rows are in test, build-output
  (`dist/`), dev-emulator, migration, README or minified files (path pattern, not each row inspected),
  and one (`oref0/www/static/js/jquery.min.js`, field `k`) is a false hit. The `_id` `$gt` cursor is
  GlycemicGPT only.
- **The brief's filtered-field list includes `srvModified` and `identifier`.** No client in this
  corpus filters on either: AndroidAPS pages with `/history/{srvModified}` (a path parameter) and
  `date$gt` or `created_at$gt`; `identifier` is a path key, and a `$in` target only in nightscout-connect.
- **The brief says reports read at most 186 days.** No such bound was found in `lib/report` at
  `official/dev`; the report client takes the user's range (`reportclient.js`, date chunks with
  `count` 10000 and 1000). Treat the figure as unconfirmed.
- **Confirmed against the brief:** the data loader loads 2 days of entries, 2.5 days of
  treatments, 372 days (31 x 12) of Profile Switch (`lib/data/dataloader.js`); xdripswift import
  goes to 365 days (`NightscoutImportService.swift:23`). The loader also reads 62 days for the
  latest single event of a type, which the brief does not mention.
- **Corpus gap (read-derived, 2026-12-18).** oref0's `bin/mm-format-ns-glucose.sh` (`d219baf9`) builds a
  Medtronic CGM entry's `date` from the wall-clock part of `dateString` plus `Z`; where `dateString` carries a
  non-zero offset the two differ by that offset, and 16.0.0's clinical-field rule refuses an entry whose `date`
  and `dateString` are one second or more apart (15.0.9 stored it). The `dateString` shape the openaps report chain
  gives at that point was not determined, and oref0 has only a profile write record here. Add an oref0
  Medtronic-CGM entries record, or confirm the shape on a rig fixture. Not a register item until it reproduces.
- **Open, not run:** whether Trio's `find[$or][0][id][$eq]` on entries matches anything (census
  section 3.3). nightscout-connect's consumer report cites lines of a server candidate
  (`ddd9b600`), not of the connector; this corpus pins the connector at its own commit.
- **Pins.** Where a consumer report names a ref, that ref is the pin. Several local checkouts have
  moved since (for example Trio's local HEAD is newer than `e41c9db37`); the corpus does not follow them.
  LoopCaregiver's query keys come from a fork (`gestrich/NightscoutKit` `d63fb73`) that is not in
  `externals/`; those claims are marked `unverified_claims`.

## Summary (generated)

<!-- BEGIN GENERATED SUMMARY -->

25 clients (4 census-only), 120 use records.

### Filtered fields and operators, by collection

**activity**

| field | operators | clients |
|---|---|---|
| `created_at` | `$gte`, `$lte` | cgm-remote-monitor |

**devicestatus**

| field | operators | clients |
|---|---|---|
| `_id` | `$in` | nightscout-connect |
| `created_at` | `$gt`, `$gte`, `$lt`, `$lte` | cgm-remote-monitor, loopcaregiver, nightscout-connect, nightscoutkit, tconnectsync |
| `device` | `$eq` | nightscout-connect |

**entries**

| field | operators | clients |
|---|---|---|
| `date` | `$gt`, `$gte`, `$in`, `$lt`, `$lte` | androidaps, cgm-remote-monitor, loopfollow, nightguard, oref0, xdrip, xdripswift |
| `dateString` | `$eq`, `$gt`, `$gte`, `$lte` | loopcaregiver, loopfollow, nightscout-connect, nightscoutkit, tconnectsync, trio |
| `id` | `$eq` | trio |
| `type` | `$eq`, `$in`, `$ne`, `equality` | androidaps, loopfollow, nightguard, oref0, xdripswift |

**profile**

| field | operators | clients |
|---|---|---|
| `created_at` | `$gt` | nightscout-connect |
| `startDate` | `$gt`, `$gte`, `$lt`, `$lte` | cgm-remote-monitor, loopfollow, nightscout-connect, nightscoutkit |

**treatments**

| field | operators | clients |
|---|---|---|
| `_id` | `$in`, `equality` | nightscout-connect, xdripswift |
| `boluscalc.foods._id` | `equality` | cgm-remote-monitor |
| `carbs` | `$exists` | oref0, trio |
| `created_at` | `$eq`, `$gt`, `$gte`, `$lt`, `$lte` | androidaps, cgm-remote-monitor, loopcaregiver, loopfollow, nightguard, nightscout-connect, nightscout-reporter, nightscoutkit, oref0, tconnectsync, trio, xdripswift |
| `duration` | `$exists`, `equality` | cgm-remote-monitor, trio |
| `enteredBy` | `$ne`, `equality` | oref0, tconnectsync, trio |
| `eventType` | `$eq`, `$in`, `equality` | cgm-remote-monitor, loopfollow, nightguard, nightscout-reporter, oref0, tconnectsync, trio |
| `glookoGuid` | `$exists`, `$in` | nightscout-connect |
| `id` | `$eq` | trio |
| `identifier` | `$exists`, `$in` | nightscout-connect |
| `notes` | `equality` | cgm-remote-monitor |
| `profilePlugin` | `$ne` | nightscout-reporter |
| `uuid` | `equality` | xdrip |

**unspecified**

| field | operators | clients |
|---|---|---|
| `<field>` | `$gte` | glycemicgpt |
| `_id` | `$gt` | glycemicgpt |
| `created_at` | `$gte`, `$lte` | cgmsim-lib, glupredkit, nightscout-cgm-skill |
| `date` | `$lte` | nightscout-cgm-skill |
| `dateString` | `$gte`, `$lte` | glupredkit |
| `eventType` | `$eq` | nightscout-cgm-skill |
| `{since_field}` | `$gte` | glycemicgpt |
| `{time_field}` | `$gte`, `$lte` | oref-digital-twin |

### Sorted fields, by collection

| collection | field | clients |
|---|---|---|
| activity | `created_at` | cgm-remote-monitor |
| devicestatus | `created_at` | cgm-remote-monitor |
| entries | `date` | androidaps, cgm-remote-monitor, nightguard |
| profile | `date` | androidaps |
| profile | `startDate` | cgm-remote-monitor |
| treatments | `created_at` | androidaps, cgm-remote-monitor |

### Fields a client writes as non-scalar (object or array)

| collection | client | fields |
|---|---|---|
| devicestatus | androidaps | `openaps`, `pump`, `uploader` |
| devicestatus | nightscoutkit | `loop`, `override`, `pump`, `radioAdapter`, `uploader` |
| devicestatus | oref0 | `(openaps, pump, uploader)` |
| devicestatus | trio | `openaps`, `pump`, `uploader` |
| profile | androidaps | `(store)` |
| profile | nightscoutkit | `basal`, `carbratio`, `loopSettings`, `sens`, `store`, `target_high`, `target_low` |
| profile | oref0 | `store` |
| profile | trio | `overridePresets`, `store` |
| settings | androidaps | `(settings document)` |
| treatments | androidaps | `icfg` |
| treatments | cgmsim-lib | `(isf)` |
| treatments | trio | `bolus`, `raw_duration`, `raw_rate` |

<!-- END GENERATED SUMMARY -->
