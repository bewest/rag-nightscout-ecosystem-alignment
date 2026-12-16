# Display settings: colour use, palette, readings and layout — proposal

*What this is: a proposal (contributor- and maintainer-facing) for cgm-remote-monitor's dashboard
display settings. **PROPOSAL; maintainer decisions of 2026-12-15 recorded in §5.** Written
2026-12-15 against cgm-remote-monitor `official/dev` at `f3a36584d`. Statements about current
behaviour are read-derived from that commit, except §3, whose fix was tested (§3).*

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

## 2. Proposal: four settings, each with one job

| setting | choices | meaning |
|---|---|---|
| **Colour use** | **Reserved** · **Immersive** | *Reserved*: readings on the chart and the current value are greyscale, as in Classic today; colour appears only when something needs attention (an active alarm, a warning or urgent pill, a stale-data warning). Colour is kept for what needs action, which makes the display faster to read and reduces fatigue. *Immersive*: every reading is coloured by its range (in range, outside target, urgent), as `colors` and `modern` do today. Many people prefer it. |
| **Palette** | **Standard** · **Colour-blind safe** | Which colours are used, under either colour use. *Standard*: today's colours. *Colour-blind safe*: a palette that people with the common forms of colour-vision deficiency can tell apart, meeting WCAG 2.2 contrast (§4). Under Reserved it changes the alarm colours; under Immersive it also changes the range colours. |
| **Readings** | **Dots** · **Line** · **Dots and line** | How sensor readings are drawn. A sensor reading is a measurement at one moment, not a continuous signal, so dots show what was measured. A line, when drawn, passes through every reading (§3). |
| **Layout** | **Responsive** · **Classic** | Page arrangement only. *Responsive* is today's Modern: it adapts to phone, tablet and desktop. *Classic* is the original fixed layout. |

None of the four changes thresholds, units, alarms, alarm sounds, calculations, plugins or
permissions. Reserved is not a weaker alarm mode: alarms, pills and their colours behave exactly
as they do in Classic today.

### Names for the settings

Proposed environment variables and their browser-setting counterparts, following the existing
pattern (server default, saved browser choice takes precedence, as `THEME` does):

| variable | values | default (proposed, §5 Q1) |
|---|---|---|
| `COLOR_USE` | `reserved`, `immersive` | `immersive` (decided) |
| `PALETTE` | `standard`, `colorblind` | `standard` |
| `READINGS` | `dots`, `line`, `both` | `dots` on both layouts (decided); Responsive offers all three |
| `LAYOUT` | `responsive`, `classic` | `responsive` |

The variable names are proposals; the maintainer chooses.

### Compatibility: `THEME` becomes an alias

`THEME` keeps working on the server and in saved browser preferences. Each old value sets all four
settings, and a new setting given explicitly overrides the alias for that setting:

| old `THEME` | colour use | palette | readings | layout |
|---|---|---|---|---|
| `default` | reserved | standard | dots | classic |
| `colors` | immersive | standard | dots | classic |
| `colorblindfriendly` | site default (immersive) ¹ | colorblind | dots | classic |
| `modern` | immersive | standard | dots ² | responsive |

¹ Decided: colour-blind is a palette, not a colour use, and applies under both Reserved and
Immersive. `colorblindfriendly` therefore sets only the palette, a palette that is actually
colour-blind friendly (§4) in place of today's yellow and red; colour use follows `COLOR_USE` or
the site default, Immersive. Visible change for these sites: in-range readings, grey today, take
the palette's in-range colour; `COLOR_USE=reserved` turns all readings grey, with colour only in
the alarm display. The release notes say so.

² Responsive defaults to dots (decided). Sites that liked the line choose `READINGS=line` or
`both`. Until the settings ship, Modern keeps drawing the line, now through every reading (§3).

No stored data, database migration or API reply changes. The `THEME` description in
`lib/server/swagger.{json,yaml}` and `docs/modern-dashboard.md` are updated with the new settings.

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

**Decided 2026-12-15: into `dev` now, for 16.0.0.** Branch `fix/modern-trace-through-readings`,
commit `370b61a70` over `official/dev` `f3a36584d`, not pushed. It uses `d3.curveMonotoneX` (in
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

## 4. Colour-blind safe palette and WCAG

Candidate palette: the Okabe–Ito set, designed to stay distinguishable under protanopia,
deuteranopia and tritanopia. A starting assignment, to be measured on both the dark dashboard and
the light report canvas:

| role | standard | colour-blind safe candidate |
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
- **Default colour use is Immersive.**
- **`colorblindfriendly` gets an actually colour-blind-friendly palette** (§4).
- **Responsive offers dots and line; the default is dots.**
- **The line fix (§3) goes into `dev` now, for 16.0.0.** The settings split is for a 16.x minor.
- **The colour-blind palette applies under both Reserved and Immersive**; the
  `colorblindfriendly` alias sets the palette only.

Open:

1. **Owner of the settings split**: Andy Low wrote the Modern theme and is named as an owner of
   `RT-BUNDLE-THEME-SPLIT`; as of 2026-12-15 none of his open PRs (#8939, #8946, #8949, #8950,
   #8967) touches the trace curve, the palette or the theme settings, and no open PR touches
   `lib/client/modern-chart.js`.

## 6. Work, when accepted

1. One shared colour function taking colour use and palette, used by the dashboard and reports;
   CSS custom properties for the alarm colours so the palette is set in one place.
2. The four settings, their browser controls, and the `THEME` alias table, with a test per alias
   row and per override.
3. The line through the readings (§3) and its label.
4. The WCAG and simulation checks (§4), recorded with their measured contrast ratios.
5. Operator text for the release notes: what each setting does in plain language, and what changes
   for sites using `THEME=colorblindfriendly`.
