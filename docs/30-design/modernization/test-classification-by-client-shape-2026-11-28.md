# Test classification by client shape: a proposal, 2026-11-28

*Contributor-facing. **Proposed, not ratified.** Written by the round-3 coordinator at the maintainer's request on
2026-11-28. Measured against the round-3 freeze line `claude/round3-phase2-20261128` @ `624dc5852` (tests only past the
image source `38be3da67`) and alignment `conformance/client-corpus/corpus.yaml` as of 2026-11-28. Counts are labelled
measured (a command was run) or read-derived. The rule this applies already exists:
[client-corpus-reference](../tenancy/multitenancy-decisions.md#client-corpus-reference). This note proposes how the test
suite follows it. Nothing here changes round 3: the work starts after K's run, in the after-freeze lane.*

## 1. The problem

Compatibility is defined by what clients send and rely on
([client-corpus-reference](../tenancy/multitenancy-decisions.md#client-corpus-reference), 2026-11-26). The test suite
was mostly written before that rule, from the code's point of view, so it treats every shape MongoDB accepts as a
contract. When a round changes behaviour for a shape no client sends, a test fails, an agent proposes product code to
keep it passing, and the question reaches the maintainer.

Round 3 examples, all on 2026-11-28:

| shape | what the test asserted | client that sends it | outcome |
|---|---|---|---|
| socket `dbAdd` entry resent without `_id` | the stored entry's `created_at` is preserved | AndroidAPS ≤ 3.2 sends the shape, but nothing reads an entry's `created_at` | a product fix was proposed; the maintainer declined it; the assertion was dropped (`24a5470e2`) |
| socket `dbAdd` of profile, food or activity with an `_id` the server already stored | a replace with new timestamps, or exactly one stored record | none: a client that has the id uses `dbUpdate`, and AndroidAPS ≤ 3.2 sends no `_id` | dropped, citing client-corpus-reference (`624dc5852`) |
| entries read with `limit` and no sort | a refusal or an answer | none: the server adds a sort on every client path | fixture rebuilt as production builds it |
| string, numeric and "twin" `_id`s | per-kind ordering and matching | none ([record-identity-parity](../tenancy/multitenancy-decisions.md#record-identity-parity)) | about 20 files repaired in S part 3 |

Each cost an agent run. The first also cost a maintainer decision.

**How big it is (measured: keyword hits with `git grep -l -i -E` over 1,129 tracked files under `tests/` at
`8b91ca6d4`; a signal, not a classification):** `twin` 45 files, string or non-hex `_id` 36, numeric `_id`/`id_kind` 94,
`NSCLIENT_ID` 34, `dbAdd` 64, `differential` 35, `parity` 71. Lane C's census (`artifacts/retired-test-census-20261128/`)
read 56 of 900 test files closely and defaulted the other 872 to `current`, so the real share is unmeasured.

**The corpus is thin exactly where the tests are thick (measured, `corpus.yaml`):** 94 use records across 18 clients,
by transport v1 70, v3 17, internal 4, **socket 3**. Sixty-four test files touch socket `dbAdd`.

## 2. The proposal

### 2.1 Three classes for every test (multitenant and differential tests first)

| class | what the test names | what it asserts | when a change makes it fail |
|---|---|---|---|
| **contract** | one or more corpus record ids (`corpus.yaml` `id`) | the reply and stored state the client relies on, matching single site | it is a real regression: fix the product |
| **property** | one invariant: tenant isolation, authorization, clinical deadline, bounded work per request, no damage to another record, no loss of an accepted in-corpus write | the invariant only, not exact replies, timestamps or error text | it is a real regression: fix the product |
| **unspecified** | neither | anything else | delete the assertion, citing client-corpus-reference; no product change; no maintainer question |

An unspecified test is deleted, not converted into a refusal test. Writing a refusal for each odd shape is still code,
and it splits the modes. The decision row already lets multitenant answer an uncovered shape "when its general
translation already handles the shape, or [with] a stable, documented 4xx".

**Scope.** Single-site-only tests (no tenant, no differential) are out of scope for the first pass. They guard the
shipping release, and their writers include personal scripts that the corpus cannot see. Changing them is release work
under the release train, not cleanup.

### 2.2 One property suite for odd shapes

Replace the per-shape oracles with one generic suite. For each write path (v1, v3, socket) and each collection, it
feeds a small fixed set of out-of-corpus shapes: duplicate known `_id`, missing time fields, non-ObjectId `_id`, an
empty body, a sort-less `limit`, and so on. It asserts only:
- no crash, and a reply within the request deadline;
- no cross-tenant effect, checked by the isolation witness;
- no second copy of an existing record;
- bounded work, by pages read at 2 d and at 2,190 d, using lane S's scan-audit harness.

Exact replies are not asserted. A shape that a client turns out to send moves into the corpus and gets a contract test.

### 2.3 Complete the socket corpus first

Before classifying, add the socket uses that are known from reading the clients (read-derived, 2026-11-28):
- AndroidAPS ≤ 3.2 NSClient v1: `dbAdd` for entries (no `_id` until acknowledged, `GlucoseValueExtension.kt`),
  treatments, device status and profile; `dbUpdate`, `dbRemove`;
- the Nightscout web client: treatments `dbAdd` and `dbUpdate` from the careportal drag (`lib/client/renderer.js`).

xDrip+'s `NSClientChat` broadcasts to AndroidAPS on the phone and is not a socket client of Nightscout.

### 2.4 One line for agents

Add one line to `AGENTS.md` §4, beside the existing "a failing test that encodes a retired decision is deleted" rule:

> A failing assertion about a shape outside the client corpus that guards no property is deleted, citing
> client-corpus-reference. It is never fixed in product code and never raised as a decision.

It replaces prose rather than adding to it: lane briefs stop restating case by case what to do with a parity failure.

## 3. How it would run

Run it in the after-freeze lane that already owns lane C's product dead code and unclear rows, after K's track-1 run, so
the candidate K measures does not move.

| step | work | model | output |
|---|---|---|---|
| 1 | Add the socket records of §2.3 to `corpus.yaml`; `make client-corpus-check` and `--verify` | Opus | corpus updated |
| 2 | Classify every multitenant and differential test file by reading its titles and assertions against the corpus; write `class`, the corpus ids or the property, and the assertions to drop | Sonnet, in batches; Opus spot-checks every `contract` row that cites no id and every `property` row | `artifacts/test-classification-<date>/classes.json`, one row per file |
| 3 | Delete the unspecified assertions, one commit per file group, citing client-corpus-reference; deleted tests need no red control | Sonnet | a tests-only branch |
| 4 | Write the property suite (§2.2) with one red control per invariant (break isolation, break bounding, allow a second copy) | Opus | one test file plus fixtures |
| 5 | Run the affected tests and one isolated suite | — | counts, suite time before and after |

Every claim is read-derived until the suite runs. The lane handoff reports files and seconds removed and lists the
assertions moved into the property suite.

**Measures of success** (signals, not gates): suite seconds removed (candidate-2 baseline 2,930.9 s summed); test
files deleted or narrowed; and, over the next round, how many failures reached the maintainer as a decision that the new
line would have closed in the lane.

## 4. What this does not do

- No new refusal paths, error codes or gates. Multitenant answers an uncovered shape however its general translation
  already does.
- No per-file tag comments in `cgm-remote-monitor`. The classification lives in the alignment artifact, so upstream test
  files gain no churn. A tag in the file can be proposed later if the artifact goes stale.
- No change to single-site-only tests in the first pass (§2.1).
- No change in round 3.

## 5. Decisions for the maintainer

1. Adopt the three classes and the deletion rule for multitenant and differential tests?
2. Keep single-site-only tests out of the first pass, or include them?
3. Adopt the `AGENTS.md` line as worded, or reword it?
4. Write the property suite (§2.2), or only delete the unspecified assertions and rely on the existing isolation and
   scan-audit tests?
