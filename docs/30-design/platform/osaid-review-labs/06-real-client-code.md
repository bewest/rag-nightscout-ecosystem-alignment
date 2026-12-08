# DRAFT brief 06: real client code against the lab (AAPS NS SDK on the JVM first)

*Contributor-facing, 2026-12-08. Claims are read-derived unless marked verified (labels as in
`00-PROPOSAL.md`). Replayed requests (`tools/review/journey-lab/clients.js`) say what we read in
client source; this brief adds lanes where the clients' **own upload code** talks to a lab
Nightscout, so what reaches the server is what the client really sends.*

**Before starting:** confirm the head commits below and that this task is still open (no later
brief supersedes it; no lane is already running in the handoffs directory). **Stop and report a
mismatch rather than reaching for the nearest thing that works.** In particular, if the AAPS SDK
does not build and run on the JVM on Linux as described below, stop and report; do not fall back to
an emulator, Robolectric or a rewrite of the client.

## The lanes

| lane | real code | runs on | state |
|---|---|---|---|
| **A. AAPS NS SDK on the JVM** (this brief) | `externals/AndroidAPS/core/nssdk`: `NSAndroidClientImpl.kt` and `remotemodel/` in `src/commonMain` | Linux, JVM | first; verify feasibility |
| B. nightscout-connect | the real Node code; the journey lab already runs its `dexcomshare` driver against a fake Dexcom Share (`tools/review/journey-lab/fake-share.js:6-10`, verified) | Linux, Node | exists; brief 02 lists it as a client |
| C. Trio and Loop apps | the apps themselves, through trio-test-harness | macOS, iOS Simulator | a question to its owner (brief 04) |
| D. NightscoutKit (Loop's upload library) on its own | `externals/NightscoutKit` | **macOS only**: 6 Swift files import HealthKit (verified, `grep` at `4ec9fd12`), so it does not build on Linux | future; could run on the same macOS runners as lane C |
| E. Android apps (AAPS 3.4 app, xDrip, followers) | the apps | Android emulator | future work (`99-OUT-OF-SCOPE.md`) |

Not real client code: `tools/kotlin-nightscout-tests/` and `tools/swift-nightscout-tests/` are
simulations written in this repository and hard-coded to the #8447 worktree (`99-OUT-OF-SCOPE.md`).

## Lane A: what was read (verified file facts, behaviour read-derived)

- At AAPS `7e1d537d49ab14430fa3821484fb1be9af628b03` (local `externals/AndroidAPS` HEAD; the corpus's
  `dev` pin for `androidaps`), `core/nssdk/build.gradle.kts` applies `kotlin("multiplatform")` and
  declares a `jvm { }` target, plus iOS targets. `jvmMain` uses OkHttp as the Ktor engine.
  `src/jvmTest` already holds wire-format and mapper tests (`NsSdkWireFormatTest.kt`,
  `RealNightscoutTreatmentTest.kt`, others). All verified by reading.
- `NSAndroidClientImpl(baseUrl, accessToken, logging, logger, dispatcher)` lives in `commonMain`
  (`NSAndroidClientImpl.kt:56-62`, verified). It takes a base URL and an access token, so it can be
  pointed at a lab site with a generated token.
- **At the corpus's `master` pin `598e2eb39c7e15876e4c42876a2162bffcb4fe5f` (2026-08-02), `nssdk` is
  an Android library** (`com.android.library`, `kotlin-android`; verified with `git show`). So lane A
  covers the 4.0-dev line only. AAPS 3.4's SDK needs lane E, or a JVM build of that tree that this
  brief does not attempt.
- Whether the module builds on Linux without the Android SDK (the gradle build includes Android
  modules, and the `kmp-test-defaults` plugin is local to AAPS) is **unverified**. That is the first
  step.

## Outcome

A strategy `client-code` in `tools/lab/ns-lab/strategies/client-code/`, on a local branch of the
tooling repository (decision 1), whose first client is AAPS's NS SDK:

1. A small JVM driver (Kotlin, outside the AAPS tree, depending on `:core:nssdk` built from a pinned
   AAPS commit) that creates `NSAndroidClientImpl` against a lab site and calls the SDK's own upload
   and read methods for the scenario: treatments (bolus, carbs, temp basal, temp target, profile
   switch), devicestatus, entries, profile, plus the reads AAPS makes after.
2. Payloads are built with the SDK's own `remotemodel` and local-model classes from synthetic
   values, never hand-written JSON, so the serialization is AAPS's.
3. The lab site sits behind brief 02's recording proxy; brief 05's extractor writes
   `observed-shapes.json` with `clients[].source = "real-code"`, `repo = "AndroidAPS"`, the AAPS
   commit, and `corpus_client = "androidaps"`.
4. The usual `osaid-review-result` with a verdict: the SDK's calls succeed and the read-back matches
   what was written.

## Source heads

- AndroidAPS `7e1d537d49ab14430fa3821484fb1be9af628b03` (and `598e2eb3…` only to confirm lane A's
  limit)
- cgm-remote-monitor `official/dev` `79144cbd006e1137bd776ffd56560debdf880e81`
- alignment `main` `12cd85d11e`: `conformance/client-corpus/corpus.yaml` (`androidaps` records),
  `tools/review/journey-lab/clients.js` (the replayed `aaps` builders, for comparison)
- briefs 01, 02 (proxy) and 05 (format, catalogue, differ)

## Authorized outside the worktree

A scratch copy of the AAPS tree (`git archive` of the pinned commit) under
`/mnt/data/nightscout-workspace/artifacts/<lane>/`, a local Gradle and JDK, local Docker (MongoDB
with `--ulimit nofile=64000:64000`, the PR server, the proxy). Nothing in `externals/` is modified or
checked out. **Nothing pushed.** Remove the scratch tree, containers and Gradle caches you created
at the end, or record in the handoff what you kept and why.

## Steps

1. **Feasibility, first and alone.** In the scratch tree, build `:core:nssdk` for the JVM and run its
   existing `jvmTest` on Linux. Record the command, JDK, whether the Android SDK was needed, and the
   time. If it needs the Android SDK or fails, stop and report.
2. The driver, depending on the built `jvm` artifact; one scenario (`common`: a bolus, carbs, a temp
   basal and a devicestatus) against a lab site with a token for a role that can write.
3. Fields, matching brief 02 where they overlap: `scenario_class` (`common`, `edge`), `edge_cases`
   (brief 05 groups; the SDK uses v3, so `api-version` and `auth` mean v3 with JWT from the access
   token), `aaps_ref` (choice, default the corpus `dev` pin), and the optional secondary client pull
   request (pattern 4 in `00-PROPOSAL.md`: an AAPS pull request is checked out instead of `aaps_ref`
   and recorded second in `tested`).
4. Compare the real-code observations with the replayed `aaps` builders' observations for the same
   scenario; report differences as brief 05 classes.

## result.json mapping

| outcome | verdict |
|---|---|
| every SDK call returns success and every read-back matches the write | `works` |
| an SDK call fails, or a read-back differs, on the PR build | `broken` |
| the SDK does not build, the site does not boot, or no call ran | `inconclusive` |

The run always exits 0 (`runs/results.py:37-39`). `tested`: the cgm-remote-monitor sha first, then
AndroidAPS and its sha, then the tooling repository.

## Acceptance

1. Step 1's feasibility result, as measured.
2. On unchanged `official/dev`, the `common` scenario: verdict `works`, and `observed-shapes.json`
   holds treatments and devicestatus observations with `source: real-code` and the AAPS commit.
3. **Red control:** on a local cgm-remote-monitor branch, make the v3 create drop one field the SDK
   sends; expect `broken`, the field named, exit 0. Revert and see `works`.
4. Vacuity: a run whose scenario makes no SDK call is `inconclusive`, never `works`.
5. The comparison with the replayed builders lists at least the fields both send, with any
   difference classed.

## Result to hand back

The feasibility record, the branch, control outputs, one sample `observed-shapes.json`, a list of
real-code versus replayed differences (each labelled reproduced only after a second run), and what
is still unmeasured. Write a handoff under `/mnt/data/nightscout-workspace/artifacts/handoffs/`.
