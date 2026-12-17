# Display settings: theme, palette and readings — proposal

*What this is: a proposal (contributor- and maintainer-facing) for cgm-remote-monitor's dashboard
display settings. **Merged: the three-setting design (§5) is in cgm-remote-monitor `dev` as
[#8986](https://github.com/nightscout/cgm-remote-monitor/pull/8986), merge `859492980` (head `d3136a283`),
2026-12-16; not yet released (16.0.0 records). Maintainer decisions of 2026-12-15 and 2026-12-16 recorded in §5;
the lab is `tools/lab/display-settings/`.**
Written 2026-12-15 against cgm-remote-monitor `official/dev` at `f3a36584d`; revised 2026-12-16 to
the three-setting design. Statements about current behaviour are read-derived from that commit,
except §3, whose fix was tested (§3).*

## 1. The problem

One setting, `THEME`, chooses four independent things at once:

| what it controls | where (official/dev `f3a36584d`) |
|---|---|
| **which readings get colour** | `sgvToColor` and `sgvToColoredRange`, `lib/client/index.js:731` and `:751` (and a copy for reports, `lib/report/reportclient.js:240`) |
| **which colours** | fixed names in CSS and code: `red`, `yellow`, `#4cff00`, `grey` (`static/css/main.css`, `lib/client/index.js:736-746`) |
| **how readings are drawn** | Classic draws dots only; Modern draws a `d3.curveBasis` line with most dots hidden at rest (`lib/client/modern-chart.js:35`, `docs/modern-dashboard.md`, "Chart meaning") |
| **page layout** | `modern` swaps in the responsive layout (`lib/client/dashboard-theme.js`, `views/index.html:2,132`) |

The four current values combine these as follows:

| `THEME` | readings coloured | colours | marks | layout |
|---|---|---|---|---|
| `default` (labelled Classic) | none: all grey; colour only in the alarm display | red, yellow | dots | classic |
| `colors` | all, by range | green, yellow, red | dots | classic |
| `colorblindfriendly` | out of range only | yellow, red (green dropped) | dots | classic |
| `modern` (the default since #8907) | all, by range | green, yellow, red | smoothed line | responsive |

So a person cannot have the responsive layout without full colour, cannot have full colour without
a red/green pair, and cannot have dots on the responsive layout. The value named
`colorblindfriendly` does not use a colour-blind-safe palette: it only removes green, and still
separates warning from urgent by yellow against red. "Modern" and "Classic" name an age, not what
the layout does.

## 2. Proposal: three settings

Decided 2026-12-16 (§5). The responsive dashboard ("Modern") has never shipped in a release, so its
name need not survive; what must be restored are two human-factors properties: a sensor reading is
a measurement at one moment, and colour is spent either on context (every reading) or reserved for
what needs attention.

| variable | values (default first) | meaning |
|---|---|---|
| `THEME` | `immersive`, `reserved`, `2014` | *immersive*: the responsive dashboard, every reading coloured by its range (in range, outside target, urgent). *reserved*: the same dashboard; readings and the current value are grey, and colour appears only when something needs attention (an active alarm, a warning or urgent value, a stale-data warning). Keeping colour for what needs action makes the display faster to read and reduces operator fatigue. *2014*: the original Classic page, as 15.0.9's built-in theme draws it (grey readings, dots only). |
| `PALETTE` | `standard`, `blue-orange` | Which colours, under every theme and in reports. *standard*: green, yellow, red. *blue-orange*: Okabe–Ito sky blue, orange and vermilion (§4), easier to tell apart with red-green colour blindness. Named for its colours, not a condition: no one palette suits every kind of colour-vision difference. |
| `READINGS` | `dots`, `line`, `both` | How readings are drawn on the responsive dashboard. Dots show what was measured; a line, when drawn, passes through every reading (§3). `2014` always draws dots. |

Urgent readings carry a non-colour cue (a ring) under every palette and theme, so urgent never
depends on colour alone (WCAG 2.2 1.4.1).

None of the three changes thresholds, units, alarms, alarm sounds, calculations, plugins or
permissions. Reserved is not a weaker alarm mode: alarms, pills and their colours behave as they do
under the other themes.

Each is set on the server or in the browser's Settings drawer; a saved browser choice takes
precedence, as `THEME` always has. Values are case-insensitive; unknown values are ignored.

### Shipped and development `THEME` values

| `THEME` | becomes |
|---|---|
| `default` (15.x built-in) | `immersive` |
| `colors` (15.x Heroku template) | `immersive` |
| `colorblindfriendly` | `immersive` with `PALETTE=blue-orange` (an explicit `PALETTE` wins) |
| `modern` (dev only, never released) | `immersive` |
| `classic` | `2014` |

Visible changes for existing sites, for the release notes: `default` and `colors` sites move to the
responsive dashboard with coloured readings, and `THEME=2014` restores the old page;
`colorblindfriendly` sites see blue, orange and vermilion, with in-range readings (grey before) now
blue; sites that liked the Modern line set `READINGS=line` or `both`. No stored data, database
migration or API reply changes.

*Superseded:* the first version of this proposal (commit `3b53034151`) split `THEME` into four
settings (`COLOR_USE`, `PALETTE`, `READINGS`, `LAYOUT`). The maintainer chose fewer settings: colour
use and layout combine into the three `THEME` values, since a full matrix is not needed.

### Comparable practice (read-derived, from general knowledge, not re-checked)

- *Reserved* follows the high-performance HMI guidance of ISA-101 and ISA-18.2 (greyscale in
  normal operation, colour for abnormal states) and aviation's dark cockpit. IEC 60601-1-8 ties
  red and yellow to alarm priority, which Reserved keeps for alarms only.
- *Immersive* matches most CGM and AID apps (xDrip+, AAPS, Loop, Trio colour readings by range).
- Dots by default, a line through the points when chosen, and breaks at gaps follow ordinary
  practice for sampled data; smoothed curves belong to aggregate views such as the AGP.
- GitHub's protanopia & deuteranopia theme replaces red and green with orange and blue; it ships
  tritanopia separately. Apple adds a separate "Differentiate Without Color" switch; the always-on
  ring covers the same need without a switch.

## 3. The line passes through the readings

`d3.curveBasis` is an approximating spline: it does not pass through its points and stays inside
them, so it rounds off peaks and dips. On today's Modern chart most dots are hidden at rest, so a
low that does not reach the urgent threshold can look shallower than the measurements were. The
values themselves are not changed in storage, alarms or tooltips, and the latest reading, urgent
readings and isolated samples stay visible (`docs/modern-dashboard.md`).

Proposed: when a line is drawn, it is straight segments between readings (`d3.curveLinear`) or a
monotone curve (`d3.curveMonotoneX`, already used for forecasts at `modern-chart.js:50`), both of
which pass through every reading. The gap rule stays: a gap longer than 1.5 times the sampling
interval, at most 7.5 minutes, breaks the line. The legend label changes from "Smoothed trend" to
"Readings" or "Sensor readings".

**Decided 2026-12-15: into `dev` now, for 16.0.0;** since 2026-12-16 it is the first commit of the
single settings PR (§5). First tested as commit `370b61a70` over `official/dev` `f3a36584d`, not pushed. It uses `d3.curveMonotoneX` (in
Nightscout's d3 bundle; `curveLinear` is not) for the Modern dashboard trace and the Day to day
report's line and fill, relabels both "Sensor readings", and updates `docs/modern-dashboard.md`.
Measured on Node 22.23.4 in a private install, no database:

- the chart test now asserts each segment ends on its reading and stays between its two readings;
  with `curveBasis` restored it fails (4 of 25), with the fix 25 pass;
- unit and dom tiers in one process: 2360 pass, 1 fails, `tests/runtime-policy.test.js`, because
  the workstation's newest installed Node (22.23.4, 24.22.1) is below the floor #8934 set
  (`^22.24.0 || ^24.24.0`); it fails the same way on any branch here; CI runs a supported Node;
- `tests/report-daytoday-durations.test.js` passes within the dom tier and fails alone on
  `official/dev` too (`moment.tz is not a function`, a load-order dependency), unrelated;
- eslint clean on the changed files; the browser (Playwright) tier was not run.

## 4. The blue-orange palette and WCAG

Candidate palette: the Okabe–Ito set, designed to stay distinguishable under protanopia,
deuteranopia and tritanopia. A starting assignment, to be measured on both the dark dashboard and
the light report canvas:

| role | standard | `blue-orange` |
|---|---|---|
| in range (Immersive only) | `#4cff00` green | `#56B4E9` sky blue |
| outside target / warning | `yellow` | `#E69F00` orange |
| urgent | `red` | `#D55E00` vermilion, plus a non-colour cue |
| reserved reading | `grey` | `grey` (unchanged) |

Orange against vermilion is weaker than blue against orange, so urgent must not rely on hue alone.
Checks before the palette ships:

1. **WCAG 2.2 1.4.1 (use of colour):** range and alarm state are also given without colour. The
   numeric value and the pill text do this today; add a non-colour cue for urgent readings on the
   chart (a larger or outlined mark) and for the alarm state (the existing text label).
2. **WCAG 2.2 1.4.11 (non-text contrast, 3:1):** each reading mark, the line and each pill border
   against its background, on the dark dashboard and the light report canvas. Measured with a
   contrast calculator, not judged by eye.
3. **WCAG 2.2 1.4.3 (text contrast, 4.5:1; 3:1 for large text):** coloured text such as the current
   value and pill values.
4. **Simulation:** screenshots of Immersive and Reserved, both palettes, run through protanopia,
   deuteranopia and tritanopia simulation; warning and urgent stay distinguishable in each.
5. **Reports:** `reportclient.js` keeps its own copy of `sgvToColor`; it follows the same palette,
   or the copy is removed in favour of one shared function.

## 5. Decisions and open questions

Decided by the maintainer, 2026-12-15:

- **Reserved** is the greyscale of Classic: readings grey, colour only in the alarm display.
- **The default is Immersive.**
- **`colorblindfriendly` gets an actually colour-blind-friendly palette** (§4).
- **Responsive offers dots and line; the default is dots.**
- **The line fix (§3) goes into `dev` now, for 16.0.0.**
- **The colour-blind palette applies under both Reserved and Immersive**; the
  `colorblindfriendly` alias sets the palette only.

Decided 2026-12-16:

- **One pull request** for the line fix and the settings, not two.
- **Three settings:** `THEME=immersive|reserved|2014`, `PALETTE=standard|blue-orange`,
  `READINGS=dots|line|both` (§2). `COLOR_USE` and `LAYOUT` are dropped; they never shipped.
- **Shipped values map to the new dashboard:** `default`, `colors` and `modern` to `immersive`,
  `colorblindfriendly` to `immersive` with `blue-orange`; `classic` is an alias for `2014`.
- **`2014`** is the original Classic page, as 15.0.9's built-in theme draws it.
- **The urgent ring applies under every palette.**
- **Two more palettes in the same PR:** `high-contrast` (low vision: every dashboard colour at least
  7:1, states apart by lightness) and `teal-violet` (blue-yellow colour blindness: outside target and
  urgent apart by hue, where `blue-orange` separates them mostly by lightness). Palette list:
  standard, blue-orange, high-contrast, teal-violet.
- **Blue-orange report shades are changed** so outside target and urgent are apart under red-green
  colour blindness on the white report (the first shades measured ΔE00 0.8 apart under protanopia).
- **The finger-stick BG check marker follows the theme and palette:** grey under Reserved and 2014,
  range-coloured under Immersive, keeping its larger white-ringed shape.
- **Reading dots are sized by the spacing between readings** (responsive themes; 2014 keeps its
  sizes). Calibration by the maintainer, scaling today's dots in a live browser: 1.5× "looks nice",
  1.68× "reads easily", 2–3× "slightly too chunky". Rule: diameter = clamp(6.5 + 0.3 × (pitch − 10),
  6.5, 13) px while readings are separate, tapering to 4.5 px as readings merge (pitch 4.5 → 2.5 px).
  Desktop 3 h ≈ 13 px (≈ 18–20 arcminutes at 60 cm); phone 3 h 6.5 px (≈ 10–11 arcminutes at 35 cm,
  below the usual 16-arcminute symbol minimum: a candidate for a formative usability check).

Open:

1. **Owner of the settings split**: Andy Low wrote the Modern theme and is named as an owner of
   `RT-BUNDLE-THEME-SPLIT`; as of 2026-12-15 none of his open PRs (#8939, #8946, #8949, #8950,
   #8967) touches the trace curve, the palette or the theme settings, and no open PR touches
   `lib/client/modern-chart.js`.

## 6. Work

1. One shared colour function taking theme and palette, used by the dashboard and reports; CSS
   custom properties for the alarm colours so the palette is set in one place.
2. The three settings, their drawer controls, and the `THEME` alias table, with a test per alias
   row and per override.
3. The line through the readings (§3) and its label.
4. The WCAG and simulation checks (§4), recorded with their measured contrast ratios.
5. Operator text for the release notes: what each setting does in plain language, and what changes
   for existing `THEME` values.

### Future work

- **Formative usability evaluation of dot size and palettes** (IEC 62366 style): a few participants,
  including people with low vision and colour-vision differences, phone and desktop at realistic
  glance distance, tasks such as "find the last low" and "which range is this reading", timed and
  scored across candidate sizes. The phone floor is the first question.
- Translations for the drawer labels.
- Other treatment markers (beyond the finger-stick check) following the palette.

`PALETTE=high-contrast` and a blue-yellow (tritan) palette, listed here on 2026-12-16, moved into the
PR the same day (§5).
