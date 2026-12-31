# How we test Nightscout

*For app authors, reviewers, and people who run a Nightscout site. It covers cgm-remote-monitor, the usual Nightscout server and website. Living document, 2026-12-31. The figures are for the development version of 16.0.0, which is not released yet.*

Nightscout sits between many apps, pumps and sensors that are built by different people. Most of our testing asks one question: **if an app that works today keeps doing what it does, will people still see the right glucose, insulin and carbs, and get their alarms?**

<!-- chart: kpis -->

Tests lower the risk of a fault. They do not rule one out. Whatever version you run, keep the alarms of your sensor, pump or phone app on.

## From an app to a test

<!-- chart: flow -->

A fault report takes the same path. We try to make the fault happen, on the published version where we can, and say so when we have only read the code. For most code fixes we add a test that fails without the fix.

## The layers of tests

Each layer answers a different question, and passing one does not replace another.

<!-- chart: tiers -->

| Layer | What it can show | What it cannot show |
|---|---|---|
| Unit, shared calculations, page logic | A rule gives the right answer, including for odd input | That the parts work together |
| Integration | A real server and database store and return the right record | What an app does with the answer |
| Browser | An automated browser can type, save and read values, with the engines of Chrome, Firefox and Safari | Phone keyboards, and Safari itself |
| Libraries | An updated library still behaves the way Nightscout needs | Faults in it that nobody has found yet |
| By hand, before a release | Whether alarms reach the phones we try, and the apps we try can upload | Every phone, app version and hosting service |

The number of tests does not measure quality. It has grown because most faults that are fixed leave a test behind, and because 16.0.0 adds new sign-in, and a way to serve many separate sites from one installation, each with its own tests.

<!-- chart: growth -->

## What the apps rely on

We read the source of open-source projects that use Nightscout, and list each kind of request they make, with the file and line. This list is the [client corpus](../../conformance/client-corpus/README.md). The grid is drawn from it.

<!-- chart: grid -->

**We did not run the apps.** We built requests the way an app's source builds them, sent them to 15.0.9 and to 16.0.0, and compared the results. A or B says that we tried some of a project's requests, not all, and not that every one was accepted. 16.0.0 refuses some, mostly from old versions or in rare cases. [Consumer compatibility](../40-migration/consumer-compatibility.md) and [client impact](../../releases/cgm-remote-monitor-16.0.0/client-impact-8921ebaa2.md) say which.

An empty square means that the list has no such request. The app may still make one. Apps whose source we cannot read, and home-made scripts, are not in the grid.

## Deciding whether a difference is right

A new version is meant to differ in places. So we send thousands of invented uploads and edits to the published version and to the new one, and compare what each stores and answers. We sort every difference into a group with a written reason. A difference that nobody can explain counts as a fault until it is understood.

<!-- chart: classes -->

**The zeros mean that this comparison found none, not that 16.0.0 has no faults.** Other checks found new faults in the same build, which have since been fixed. A fault that both versions share is not a difference, so it does not show here.

Most of the intended changes are about the identifier that marks a record. The largest group (1,886) is that a blank or placeholder identifier no longer counts as one. The next (407) is that a record sent again no longer makes a second copy. The numbers count test cases, not people or apps affected. The [write compatibility report](../../site/pages/cgm-remote-monitor-16.0.0-write-compatibility.html) lets you look up single cases from an earlier run, and [decisions](../../releases/cgm-remote-monitor-16.0.0/decisions.md) records what was decided, and why.

## Four faults, from report to test

These are fixed in the development version only. **If you run 15.0.9, you still have the first three, and part of the fourth.**

- **A reading of 39, shown as LOW, raised no low alarm.** We reproduced it with the alarm code. Now 39 raises the alarm, as 40 does. Tests: [simple alarm](https://github.com/nightscout/cgm-remote-monitor/blob/1bc00a1a8/tests/simplealarms.test.js), [predicted low](https://github.com/nightscout/cgm-remote-monitor/blob/1bc00a1a8/tests/ar2.test.js).
- **`7,5` units typed with a comma could be saved as 75.** The people who reported and fixed it reproduced it in real browsers. It depends on the browser's language. Now a comma or a point marks the decimal, and unclear text is refused. On 15.0.9, type a decimal point and check the amount before you confirm. Tests: [reading the number](https://github.com/nightscout/cgm-remote-monitor/blob/1bc00a1a8/tests/client-core/typed-number.test.js), [typing it in a browser](https://github.com/nightscout/cgm-remote-monitor/blob/1bc00a1a8/tests/browser/careportal.test.js).
- **A meal typed with 3.5 g of protein could stop AndroidAPS 3.4 from loading treatments.** We reproduced it with AndroidAPS's data types, not in the app. Now protein, fat and duration are rounded to whole numbers when you type them. Test: [form numbers](https://github.com/nightscout/cgm-remote-monitor/blob/1bc00a1a8/tests/client-core/careportal-form-numbers.test.js).
- **A Loop remote command could be sent twice.** The development version could repeat one by itself, which 15.0.9 does not do. Both could also say that a command had failed when it may still arrive. We reproduced this with a stand-in for Apple's service. Now each command is sent once, and the answer says if it may still arrive. On 15.0.9, check Loop before you send a command again. Test: [single send](https://github.com/nightscout/cgm-remote-monitor/blob/1bc00a1a8/tests/loop-single-send.test.js).

Known faults are in the [defect register](../30-design/remedial/nightscout-backfix-register.md), except security reports that are still private. Entries say whether a fault was reproduced or only read from the code.

## When the tests run

| When | What runs |
|---|---|
| On every proposed change | Server and database tests on five pairs of Node.js and MongoDB versions. Tests that need no database, on the oldest and newest Node.js. Browser tests with three engines. The tests for serving many sites, with PostgreSQL and Vault. Installing on Windows, and building the Docker images for two processor types |
| Before a release, by machine | The same on more versions of Node.js, with the oldest and newest supported MongoDB. Then installing, upgrading and going back, and report totals compared with the last release |
| Before a release, by people | Alarms on real phones, uploads from real apps, sign-in and hosting. A small group of volunteers runs the new version first |

**For 16.0.0 the checks before a release are not finished.** Most of the checks by people are still to do, and the machine checks have to run again on the final build. The [path to the tag](../../releases/cgm-remote-monitor-16.0.0/path-to-tag.md) lists what is left. The [16.0.0 colophon](../../site/pages/cgm-remote-monitor-16.0.0-colophon.html) has the test evidence so far.

## What this does not show

- **How the apps behave.** What an app sends, and what it does with the answer, comes from reading its source at one version.
- **Every old database.** The data in the tests is invented. Yours can hold records that nobody thought to try.
- **The newest build, in the comparisons.** The app requests and the sorted differences are from earlier builds of 16.0.0, which the charts name. They have not been repeated since the last changes.
- **Faults that are known and still open.** Some can stop new readings or alarms. Read the [known issues](../../releases/cgm-remote-monitor-16.0.0/known-issues.md) before you upgrade.

## How to help

- **You write an app:** look for it in the [client corpus](../../conformance/client-corpus/README.md). If a request is wrong or missing, [open an issue here](https://github.com/bewest/rag-nightscout-ecosystem-alignment/issues) with the app, its version and the line of source.
- **You run a site:** when something looks wrong, [open an issue for Nightscout](https://github.com/nightscout/cgm-remote-monitor/issues) with the Nightscout version, the app and its version, and what you expected. Leave out names, tokens and your site's address.
- **You review code:** start with the [reviewer guide](REVIEWER-ONBOARDING.md).
