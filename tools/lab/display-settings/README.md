# display-settings — screenshots of Nightscout's display settings

*Contributor-facing.* Shows what each display setting looks like on the same synthetic day, for
the [display settings proposal](../../../docs/30-design/modernization/display-settings-proposal.md):
today's `THEME` values, the Modern line before and after the fix that draws it through every
reading (§3), and, from the feature branch, the settings `THEME` (immersive, reserved, 2014),
`PALETTE` (standard, blue-orange, high-contrast, teal-violet) and `READINGS` (dots, line, both)
(§2), with reading dots sized by the spacing between readings. Synthetic data only.

**Question.** For each combination of display settings, what do the main page (desktop and phone)
and the Day to day report show for the same readings, and does the line pass through them?

## Command

```bash
# today's THEME values on the fix branch, and Modern on official/dev before the line fix
tools/lab/display-settings/lab.sh \
  --tree fix=/mnt/data/nightscout-workspace/worktrees/cgm-remote-monitor/modern-trace-20261215 \
  --tree base=/mnt/data/nightscout-workspace/worktrees/cgm-remote-monitor/display-lab-base-20261215

# THEME/PALETTE/READINGS: a tree of feat/display-settings with its own npm ci (see below)
tools/lab/display-settings/lab.sh --matrix tools/lab/display-settings/matrix-settings.json \
  --tree feature=/mnt/data/nightscout-workspace/worktrees/cgm-remote-monitor/display-lab-feature-20261215

# a subset of a matrix by id
LAB_ONLY=drawer-standard,alarm-reserved-standard tools/lab/display-settings/lab.sh --matrix ... --tree ...

# one live instance to click through (settings drawer switches the theme in the browser)
tools/lab/display-settings/lab.sh --serve fix-modern --tree fix=<tree>
```

Each tree needs `npm ci` (its own `node_modules`, so its own client bundle: the page loads
`node_modules/.cache/_ns_cache/public/js/bundle.*.js`, built at install, not the tree's source; a
copied or stale `node_modules` serves another tree's client, and `run.json` records each tree's bundle
time to check against) and a Node in its
`engines` range: `NODE_BIN` defaults to the workspace's Node 24.24.0. Screenshots use the
`playwright-core` installed in the first tree and its cached Chromium headless shell
(`PLAYWRIGHT_FROM` points elsewhere). Docker must be able to start `mongo:7` (`MONGO_IMAGE`).

## What it does

- `lab.sh` starts a MongoDB container of its own (`--ulimit nofile=64000:64000`, a free loopback
  port, database `display_settings_lab_test`), prints the server version, runs `lab.js`, and on
  exit, including Ctrl-C, stops the servers and removes the container and its volumes.
- `lab.js` boots a tree once to seed the data over REST with a generated `API_SECRET` (held in
  memory, never written), then, for each combination in the matrix whose tree was given, starts that
  tree's server with the combination's environment, captures the main page at 1440×900 and at
  390×844 (phone, touch, 2× pixels) and the Day to day report for the last two days at desktop
  width, and stops the server. Every page's clock is fixed two minutes after the last reading, so
  all combinations show the same chart.
- The matrix is a JSON file: `env` for all combinations, then `combos` of `{id, tree, env, note}`.
  `matrix-current.json` holds `THEME` = `default`, `colors`, `colorblindfriendly`, `modern` on the
  fix branch and `modern` on the base. `matrix-settings.json` holds immersive/reserved ×
  each of the four palettes (dots; line and both for standard and blue-orange), `THEME=2014` with
  each palette and with `READINGS=line` (ignored), each `THEME` alias (`default`, `colors`,
  `modern`, `colorblindfriendly`, `classic`), no display setting at all (the defaults), and the
  defaults at focus ranges 3, 6, 12 and 24 h (`rangeHours`: the shot clicks the page's own Hours
  control, `.focus-range li[data-hours=N]`, as a user would). Its `numbered` list names the PR
  screenshot set (`NN-description-viewport`), copied into `<run>/numbered/`. A
  combination whose tree is not given is skipped and listed in `run.json`.
- Both matrices set `DISABLE=ar2` and `SHOW_FORECAST=none`: no forecast cone on the chart.
  `matrix-settings.json` also sets `ALARM_TYPES=simple` (without AR2, the default alarm type
  `predict` would leave no glucose alarms) and turns off the server's stale-data alarms
  (`ALARM_TIMEAGO_WARN`, `ALARM_TIMEAGO_URGENT` = `false`) so a long run's later shots carry no
  stale-data alarm.
- A combination may list `shots`. `drawer` opens the settings drawer on the desktop page and scrolls
  to the display-setting groups (Theme, Palette, Show readings as), recording which are checked.
  `"scenario": "alarm"` combinations run last: before the first, one 48 mg/dL reading is uploaded at
  the real time (the server alarms only on a reading under 10 minutes old by its clock), their page
  clocks sit one minute after it, and the shot waits for the page's urgent alarm state. So their chart
  is shifted by the run's length against the other rows. No notification service is configured, so
  no alarm leaves the machine.

**Data**, 24 h of 5-minute readings ending at the run's start: a high near 280 mg/dL about 14 h
before and an urgent low near 45 about 6 h before. Inside the default 3 h window, each extreme is
one reading:

- (a) an in-range dip, 140 to 85 and back over 20 minutes, centred 160 minutes before; every reading
  is green;
- (b) a high, 190 to 235 and back, centred 125 minutes before; every reading is yellow;
- (c) a low to 62, centred 100 minutes before, where the reading colour changes.

Then a 20-minute gap from 60 to 40 minutes before, and in range since. Also a profile, two meal
boluses, a correction bolus, a carb correction, a BG Check treatment (30 minutes before, 114
mg/dL), a note, and one meter reading uploaded as an entry of type `mbg` (80 minutes before, 118
mg/dL), which the dashboard draws as the finger-stick marker; the BG Check treatment is drawn
separately, as a treatment marker. Default thresholds
55/80/180/260 mg/dL, UTC.

**Line measurement.** The Modern trace is split into runs where the reading colour changes
(`lib/client/glucose-trace.js`), and a run's end points are exact, so a smoothing spline rounds
only extremes inside one run: (a) and (b), not (c). For each page that draws `path.modern-trace`,
`lab.js` maps each marker reading's dot and the focus chart's trace paths to screen pixels
(`getScreenCTM`; the paths are sampled every 0.25 px of length). It records, as `lineFit` in
`run.json` and on the contact sheet, the vertical distance between the reading and the line at the
reading's x. (c) is the control: 0 on any curve.

**Other measurements**, per main-page shot in `run.json` and `measurements.json`: sensor-reading dot
fills by colour (type `sgv` only, from 8321ed0 on), the finger-stick marker (`mbg`) and BG Check
treatment marker fills, and `dotSize`: the rendered diameter of ordinary and latest reading dots
(2 r × the dot's screen scale), the chart width (`#chartContainer` less 24 px on the responsive
page) and the selected range, and the diameter the rule in `lib/client/reading-dots.js` gives for
that spacing, recomputed in `lab.js` from the rule as written. `warnPill` reads the border colour of
a warning pill on the responsive page; with none on the page, the `warn` class is added to one
ordinary pill after the screenshot and the computed border read.

## Output

`/mnt/data/nightscout-workspace/artifacts/display-settings-lab/<run-id>/` (`LAB_OUT` moves it):
`<combo>-{desktop,phone,report}.png`, `numbered/` (the matrix's `numbered` set), `measurements.json`
(the measured values only), `index.html` (contact sheet, labelled with each
combination's settings and tree), `run.json` (trees and heads, MongoDB, Node and Playwright
versions, and per shot what the page drew: reading dot fill colours over all readings, line
segments, the line's label, the page's theme class, the urgent-reading rings `circle.urgent-cue` by stroke colour) and each server's log. Outputs stay out of Git.

## Limits

- Screenshots plus one measurement (`lineFit`), no assertions: the lab shows the settings; whether a palette passes WCAG contrast
  or colour-vision simulation (proposal §4) is a separate measurement. The per-shot `seen` record is
  a diagnostic, not a gate.
- One data set, one moment: one alarm (urgent low, in the alarm rows of `matrix-settings.json`); no
  warning alarm, stale data, or loop/pump pills.
- Chromium only, one desktop and one phone size, mg/dL, the dark dashboard and the light report.
- The report is captured at desktop width only.

- The live instance (`--serve`) gets no new readings: after 15 and 30 minutes the page shows the
  stale-data warning and urgent alarm, which is Nightscout's normal behaviour, not a lab fault.

## Results, run `current-20261215` (2026-12-15)

Trees: fix branch `fix/modern-trace-through-readings` `370b61a70`, base `official/dev`
`f3a36584d`. MongoDB 7.0.48 (`mongo:7`), Node 24.24.0, playwright-core 1.63.0 (Chromium headless
shell 1243). All 15 shots taken. Drawn reading dots by fill colour, from `run.json` (286 readings):

| combination | drawn dots by fill | line |
|---|---|---|
| `THEME=default` | 284 grey `rgb(128,128,128)` | none |
| `THEME=colors` | 258 green `rgb(76,255,0)`, 17 yellow, 9 red | none |
| `THEME=colorblindfriendly` | 258 grey, 17 yellow, 9 red | none |
| `THEME=modern`, fix | 9 red (urgent), 1 green (latest); others hidden | labelled "Sensor readings" |
| `THEME=modern`, base | the same | labelled "Smoothed trend" |

`colorblindfriendly` only greys the in-range readings and keeps yellow against red, as the proposal
(§1) read from the code. This run's only shaped low (62 mg/dL) is where the reading colour changes,
which is a run end point, so both trees draw the same nadir there; the run below measures extremes
inside one colour run.

## Results, run `current-20261215-extremes` (2026-12-15)

Same trees and versions, with the data above (markers (a) to (c)). All 15 shots taken. The
distance in screen pixels between each extreme reading and the drawn line at its x (`lineFit`):

| tree | view | (a) dip to 85, one run | (b) high to 235, one run | (c) low to 62, colour change |
|---|---|---|---|---|
| fix `370b61a70` (monotone) | desktop | 0 | 0 | 0 |
| fix | phone | 0 | 0 | 0 |
| base `f3a36584d` (basis) | desktop | 14.90 (line above the reading) | 5.56 (line below) | 0 |
| base | phone | 10.78 | 4.02 | 0 |

On the base tree the line makes the in-range dip look shallower and the high lower than the
readings; on the fix branch it passes through both. The run above, `current-20261215`, had only
the colour-changing low (c), so its before and after looked the same at the nadir.

## Results, run `settings-20261216-b8e617c` (2026-12-16)

Tree: `feat/display-settings` `b8e617c35` (own `npm ci` and bundle). MongoDB 7.0.48 (`mongo:7`),
Node 24.24.0, playwright-core 1.63.0. All 27 combinations, every shot taken; `measurements.json`
beside `run.json`. 286 readings, 284 drawn (as on 15.0.9's pages); 11 urgent readings are bound to
dots, 9 of them drawn, and each drawn urgent reading has a ring. Desktop and phone agree.

| combination | drawn dots by fill | rings (urgent) | lineFit (a)/(b)/(c), px |
|---|---|---|---|
| defaults; immersive standard dots; aliases `default`, `colors`, `modern` | 253 green, 22 yellow, 9 red | 9 red | no line |
| immersive standard line | 9 red, 1 green (latest) | 9 red | 0 / 0 / 0 |
| immersive standard both | 253 green, 22 yellow, 9 red | 9 red | 0 / 0 / 0 |
| immersive blue-orange dots; alias `colorblindfriendly` | 253 sky blue, 22 orange, 9 vermilion | 9 vermilion | no line |
| immersive blue-orange line | 9 vermilion, 1 sky blue | 9 vermilion | 0 / 0 / 0 |
| immersive blue-orange both | 253 sky blue, 22 orange, 9 vermilion | 9 vermilion | 0 / 0 / 0 |
| reserved, either palette, dots or both | 284 grey | 9 grey | both: 0 / 0 / 0 (phone (a) 0.01) |
| reserved, either palette, line | 10 grey | 9 grey | 0 / 0 / 0 (phone (a) 0.01) |
| 2014, either palette; 2014 + `READINGS=line`; alias `classic` | 284 grey, Classic page | 9 grey | no line |
| alarm (48 mg/dL), immersive standard / blue-orange | as immersive | 10 red / 10 vermilion | n/a |
| alarm, reserved standard / blue-orange | 284 grey | 10 grey | n/a; value box red / vermilion |

Aliases: `classic` is byte-identical to 2014, `colors` and `modern` to immersive standard dots;
`default`, `colorblindfriendly` and the defaults differ from their targets only by 4 to 18
anti-aliased pixels in the delta pill. The drawer shows Theme, Palette and Show readings as, with the
server's values checked. Observed beyond the spec: the finger-stick BG check (a treatment, not a
sensor reading) is drawn red under every theme and palette, reserved and blue-orange included.

## Results, run `settings-20261216-8321ed0` (2026-12-16)

Tree: `feat/display-settings` `8321ed047` (8 commits on `official/dev` `285e944a8`; own `npm ci`
and `npm run bundle`, bundle checked for `palette-teal-violet` and the dot-size constants). MongoDB
7.0.48 (`mongo:7`), Node 24.24.0, playwright-core 1.63.0. All 37 combinations, every shot taken;
`numbered/` holds the 34-image PR set. 286 sensor readings, 284 drawn; 9 urgent readings drawn,
each with a ring. Desktop and phone agree on every colour.

| combination | sensor dots by fill | rings (urgent) | finger-stick (`mbg`) | lineFit (a)/(b)/(c), px |
|---|---|---|---|---|
| defaults; immersive standard dots; aliases `default`, `colors`, `modern` | 253 `#4cff00`, 22 yellow, 9 red | 9 red | `#4cff00` | no line |
| immersive standard line / both | line: 9 red, 1 green (latest); both: as dots | 9 red | `#4cff00` | 0 / 0 / 0 |
| immersive blue-orange dots; alias `colorblindfriendly` | 253 `#56B4E9`, 22 `#E69F00`, 9 `#D55E00` | 9 `#D55E00` | `#56B4E9` | no line |
| immersive blue-orange line / both | line: 9 `#D55E00`, 1 `#56B4E9`; both: as dots | 9 `#D55E00` | `#56B4E9` | 0 / 0 / 0 |
| immersive high-contrast dots | 253 `#77DD99`, 22 `#FFFF55`, 9 `#FF7766` | 9 `#FF7766` | `#77DD99` | no line |
| immersive teal-violet dots | 253 `#40E0D0`, 22 `#8F7BFF`, 9 `#FF2A1A` | 9 `#FF2A1A` | `#40E0D0` | no line |
| reserved standard, blue-orange, teal-violet (dots, both) | 284 grey `#808080` | 9 grey | grey | both: 0 / 0 / 0 (phone (a) 0.01) |
| reserved, line | 10 grey | 9 grey | grey | 0 / 0 / 0 (phone (a) 0.01) |
| reserved high-contrast dots | 284 `#B0B0B0` | 9 `#B0B0B0` | `#B0B0B0` | no line |
| 2014 standard, blue-orange, teal-violet; `READINGS=line` ignored; alias `classic` | 284 grey, Classic page | 9 grey | grey | no line |
| 2014 high-contrast | 284 `#B0B0B0`, Classic page | 9 `#B0B0B0` | `#B0B0B0` | no line |
| alarm (48 mg/dL): immersive standard / high-contrast | as immersive | 10 red / 10 `#FF7766` | n/a | n/a; value box red / `#FF7766` |
| alarm: reserved standard / teal-violet / blue-orange | grey | 10 grey | n/a | n/a; value box red / `#FF2A1A` / `#D55E00` (screenshot pixel) |

The BG Check *treatment* (careportal, 114 mg/dL) is drawn `rgb(255,0,0)` with a grey outline under
every theme and palette, 2014 and reserved included: `8321ed047` recolours the meter-reading
marker (`mbg` entries), not the BG Check treatment marker (`lib/client/renderer.js`
`prepareTreatCircles`, `fillColor`), which is what the previous run saw red.

Warning-pill border (`.pill.warn`, none on the page; class added after the shot): `#FFFF55` under
high-contrast (immersive and reserved), `#5b4c20` under the other palettes, as the CSS specifies.

**Dot sizes**, rendered diameter (2 r × screen scale) against the rule recomputed from the chart
width (1388 px desktop, 342 px phone) and the range, 5-minute readings. Every responsive shot
matched to 0.01 px, ordinary and latest dot (`diameterMatches` in `measurements.json`):

| view | range | pitch, px | ordinary Ø measured / rule | latest Ø measured / rule |
|---|---|---|---|---|
| desktop | 3 h | 38.56 | 13 / 13 (cap) | 16 / 16 |
| desktop | 6 h | 19.28 | 9.28 / 9.28 | 12.28 / 12.28 |
| desktop | 12 h | 9.64 | 6.5 / 6.5 | 9.5 / 9.5 |
| desktop | 24 h | 4.82 | 6.5 / 6.5 | 9.5 / 9.5 |
| phone | 3 h | 9.50 | 6.5 / 6.5 | 9.5 / 9.5 |
| phone | 6 h | 4.75 | 6.5 / 6.5 | 9.5 / 9.5 |
| phone | 12 h | 2.38 | 4.5 / 4.5 (merged) | 9 / 9 |
| phone | 24 h | 1.19 | 4.5 / 4.5 (merged) | 9 / 9 |
| either, 3 h | `READINGS=both` / `line` | | 7.8 desktop, 3.9 phone / 0.6 × full; line 2.6 / 2.6 | as dots |

2014 keeps its width-step sizes: 8 px desktop, 6 px phone, latest the same.

## Results, run `settings-20261216-5393c3d` (2026-12-16)

Tree: `feat/display-settings` `5393c3dd6` (8 commits on `official/dev` `285e944a8`; the last,
amended from `8321ed047`, also colours the BG Check treatment marker; bundle checked for the
change). MongoDB 7.0.48, Node 24.24.0, playwright-core 1.63.0. All 37 combinations, every shot
taken; `numbered/` holds the 34-image PR set.

The BG Check treatment (114 mg/dL, in range) now follows THEME and PALETTE like the meter reading,
desktop and phone alike, grey outline unchanged:

| combination | BG Check treatment fill |
|---|---|
| immersive standard (dots, line, both); defaults; aliases `default`, `colors`, `modern`; sizing rows | `#4cff00` |
| immersive blue-orange (dots, line, both); alias `colorblindfriendly` | `#56B4E9` |
| immersive high-contrast | `#77DD99` |
| immersive teal-violet | `#40E0D0` |
| reserved standard, blue-orange, teal-violet; 2014 standard, blue-orange, teal-violet; `READINGS=line` ignored; alias `classic` | grey `#808080` |
| reserved high-contrast; 2014 high-contrast | `#B0B0B0` |

Against `settings-20261216-8321ed0`, every other measured value is the same in all 37 combinations
(sensor dot fills, urgent readings and rings, `mbg` marker, lineFit, dot diameters, warning-pill
border, current value), except one class string: the first alarm shot (immersive standard, desktop)
read `container inrange alarming urgent` where the earlier run read `container alarming urgent`. Its
screenshot shows the same red urgent value box; the class was read while the page was updating to
the alarm reading.
