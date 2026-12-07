# EQForge TUI — "Nocturne" Redesign

## Intent and why

Rebuild the terminal UI's visual and interaction design from the ground up so it
looks and feels like a native part of Erfan's riced niri/DMS desktop, rather than
a generic dark dashboard. It is the daily-driver interface for EQForge on a
keyboard-first Linux setup: it should be calm, spacious, precise, and pleasant to
look at for long sessions.

## Goals

- A coherent visual system built on Erfan's current Material You / DMS palette:
  near-black `#131315`, text `#e4e2e3`, periwinkle `#bec6de`, pink `#e2bbdb`,
  coral `#ffb4ab`, JetBrains Mono NF.
- Replace the stock Textual chrome: no 26-column button sidebar, no default
  `Footer`, no generic boxed cards.
- A signature response curve: smooth periwinkle area fill with a gradient, a
  restrained dB grid, and log-frequency labels.
- A compact "signal" column that reads like an audio plugin: loudness meter,
  peak, latency, output, chain capsules, A/B slots, and live controls
  (start/stop engine, bypass). "Transport" is deliberately not playback
  control — EQForge has no player, and nothing may imply one.
- The same four workspaces (Dashboard, Profiles, Analyze, System) and all
  existing behavior, backend calls, IDs, and keyboard shortcuts.
- First-class keyboard use, with mouse support preserved.
- Graceful layout from 140 columns down to 90 columns, and 44 rows down to 26.

## Non-goals

- Changing the backend, daemon, profile store, analysis, or DSP behavior.
- Adding new audio features or new daemon RPC methods.
- A second audio engine, web view, or GUI rewrite.
- True terminal transparency or terminal-level blur (the terminal owns that).
- Nerd Font private-use glyphs as a hard requirement.

## Anti-goals

- Neon cyberpunk, rainbow gradients, or "hacker terminal" ASCII art.
- Boxes inside boxes, heavy 1-cell borders on every surface, or dense btop-style
  telemetry walls.
- Emoji as UI icons.
- Recoloring the current layout and calling it a redesign.
- A redesign that breaks existing TUI tests or the keyboard contract.

## Constraints

- Textual `>=8.2,<9` (installed: 8.2.8); Python >= 3.10.
- The TUI must keep working when no daemon is running and when PipeWire is
  unavailable; optional components remain "not installed", never fake success.
- The existing behavioral tests in `tests/test_tui.py` are the contract:
  `#content` workspace switching, `#dash-active`, `#profile-search`,
  `#profile-list`, `#activate-profile`, `#analysis-lufs`,
  `#analysis-spectrum`, `b`, `a`, `r`, `?`, `q`.
- Only character-cell rendering: no images, no font-size control, no real
  translucency.
- No new runtime dependencies.
- Real terminal cell aspect ratio is roughly 1:2; charts must be designed for it.

## Approaches

1. **Recolor the existing theme only.** Swap Tokyo Night for the Nocturne
   palette. Cheap, but keeps the generic sidebar/card/footer structure and the
   dot-matrix curve. Rejected: it does not deliver the requested redesign.
2. **Nocturne full chrome rebuild — selected.** Keep the four workspaces and all
   behavior, but rewrite `app.py`'s composition, `render.py`'s drawing, and
   `theme.tcss` around a new visual system. Highest quality jump with contained
   risk.
3. **Rack / full-canvas mixing desk.** Remove the sidebar, use a channel strip
   and inspector, tabs on top. More distinctive, but a bigger UX rewrite, less
   room for the profile library, and further from the DMS card language.
   Rejected for this pass.

Erfan selected approach 2.

## Design system

### Palette tokens

| Token | Value | Use |
|---|---|---|
| `bg` | `#131315` | screen |
| `surface` | `#1a1a1f` | cards, rail, top bar |
| `surface_alt` | `#212127` | inputs, chips, hover |
| `surface_hi` | `#2a2a32` | focused/selected surfaces |
| `border` | `#2e2e37` | card and rail borders |
| `border_hi` | `#44444f` | focus rings, dialog borders |
| `text` | `#e4e2e3` | primary text |
| `text_muted` | `#9a9aa3` | labels, secondary information |
| `text_dim` | `#62626c` | hints, disabled |
| `primary` | `#bec6de` | accent, curve, active states |
| `primary_hi` | `#d9dff0` | curve highlight, selected text |
| `secondary` | `#e2bbdb` | warnings, spectrum accents |
| `danger` | `#ffb4ab` | errors, destructive actions, hot meter |

No green: like Erfan's terminal theme, state is carried by periwinkle, pink, and
coral plus explicit labels and glyphs. Colour is never the only signal.

### Typography and chrome

- Section labels: uppercase, muted, single row, generous space after.
- One hero value per card, bold text colour; supporting numbers right-aligned.
- Cards: `surface` background, `round` border in `border`, 1 cell gap between
  cards, 1-2 cells internal padding. Cards float on `bg`; no nested boxes.
- Active nav item: filled periwinkle capsule with dark text (`#20202a`).
- Buttons: flat 1-row chips, no borders. Primary = filled periwinkle; secondary =
  `surface_alt` with text colour; destructive = transparent with coral text.
- Glyphs: only broadly available geometric/box characters
  (`◆ ◈ ◉ ◎ ● ○ ▰ ▱ █ ▀ ▄ ─ │ ╭ ╮ ╰ ╯ ·`), never Nerd Font private-use icons.
- Top bar (1 row): brand, engine/PipeWire state dots, active profile and slot,
  clock, `? help`, `q quit`.
- Bottom key bar (1 row): context-sensitive key hints; replaces Textual `Footer`.

### Layout

There is no rounded frame around the whole screen. The app is a flat top bar
(1 row), the workspace body (1fr), and a flat key bar (1 row). Only cards and
dialogs are rounded surfaces; nothing sits inside a second box.

```
 ◈ EQFORGE   ● engine  ● pipewire        FLAT · SLOT A        03:22  ?  q
 ──────────────────────────────────────────────────────────────────────────────
 ◆  Overview   ╭─ RESPONSE ──────────────────────────╮ ╭─ SIGNAL ─────────────╮
 ◈  Profiles   │        ╭──╮                          │ │ -23.4 LUFS          │
 ◉  Analyze    │   ─────╯  ╰───────                   │ │ ▰▰▰▰▰▰▱▱▱▱▱▱▱▱▱    │
 ◎  System     │                                      │ │ peak -1.1 · 1024 fr │
               ╰──────────────────────────────────────╯ │ GAIN · EQ 5 · LIMIT │
                 ╭─ CHAIN ────────────────────────────╮ │ A flat  B music     │
                 │ gain → eq(5) → xfeed off → limiter │ │ [Start] [Bypass]    │
                 ╰────────────────────────────────────╯ ╰─────────────────────╯
 1-4 navigate · b bypass · a A/B · r refresh · ? help · q quit
```

- Left rail: 20 columns expanded, 6 columns icon-only below 120 columns.
- Dashboard: header row, then response card (2fr) + signal card (1fr, min 34),
  then a chain strip. Panes scroll vertically at short heights.
- Profiles: list card (40 cols) + detail card (1fr); stack vertically below 100
  columns.
- Analyze: path row, metric row, spectrum card (2fr) + advisor card (1fr).
- System: metric row, controls card + devices card, activity card.
- Dialogs: centered `surface` card, dim `#000000cc` backdrop, 1-row inputs,
  chip buttons.
- Breakpoints: 120 (rail expands), 100 (profile panes stack), 90 (minimum
  supported width). Below 90 the UI stays functional but may clip decorations.

## Review resolutions

These were open in the first draft and are settled here so the plan has no
remaining guesswork.

1. **No screen frame; flat top and key bars.** The outer rounded frame is not
   chrome. The top bar and key bar are flat 1-row strips separated by a single
   `border` rule. Total fixed chrome: 2 rows, not 6. Cards are the only rounded
   surfaces, and cards never contain other bordered cards.
2. **The key bar doubles as the status line.** Idle: context key hints.
   While an operation runs or a message is set, the hints are replaced by the
   message (primary for progress, coral for failure) and revert after ~4 s or
   when the operation completes. `_set_status()` keeps its existing call sites
   and writes to the key bar; no status row is added. Hard errors that need
   attention may still use `notify()` toasts. `render_status()` owns the top
   bar's engine/PipeWire/active-profile state cluster, not the transient line.
3. **"Transport" means live engine controls, never playback.** The signal card
   hosts Start/Stop engine, Bypass, and clickable A/B capsules alongside
   read-only telemetry. There is no play/pause/seek affordance anywhere. The
   dashboard quick-action buttons remain for discoverability, wired to the same
   handlers.
4. **Output and rate stay on the Dashboard**, inside the signal card as compact
   `OUT` and `RATE` rows. Long PipeWire node names are middle-truncated in
   Python to the card's usable width with `…` (never wrapped). The top bar keeps
   only the PipeWire state dot.

## What Erfan decided

- Direction A, "Nocturne": rail + floating cards + hero response curve + signal
  column, matching his current rice palette.
- A full rebuild of chrome and rendering, not a recolor.

## Calls made by the builder (check these while reading)

1. **Keep the information architecture and IDs.** The redesign is visual and
   interaction-level, not a new app. All existing behavior and tests survive.
2. **No green token.** Periwinkle/pink/coral plus labels/glyphs carry state, in
   line with the terminal palette. This avoids a colour that his rice does not
   use.
3. **Custom flat top bar and key bar instead of `Footer`.** More control, better
   match; `1-4`, `b`, `a`, `r`, `?`, `q` stay. The key bar doubles as the
   transient status line, so no extra row is spent.
4. **Flat chip buttons instead of boxed Textual buttons.** Cleaner, more
   ricing-native; click targets remain full rows.
5. **Unicode geometric glyphs only, no Nerd Font PUA.** Looks right in his
   terminal and degrades safely elsewhere.
6. **Cards float with rounded borders and 1-cell gaps.** This is the DMS card
   language; no nested boxes, and no outer screen frame.
7. **No decorative animation.** Live meters and status dots update with real
   data; no pulsing or scrolling gimmicks that would distract or burn CPU.
8. **A `palette.py` module is the single source of colour values**, mirrored by
   explicit hex values in `theme.tcss`; a test asserts the mirror stays in sync.

## Implementation shape

- `eqforge/tui/palette.py` (new): tokens and small helpers (hex→Rich style,
  gradient sampling).
- `eqforge/tui/render.py` (rewrite): `render_response()`, `render_meter()`,
  `render_chain()`, `render_status()`, text helpers. Pure functions, unit-tested.
- `eqforge/tui/widgets.py` (new): `MetricCard`, `CurveView`, `TopBar`, `NavRail`,
  `KeyBar`, `Chip`, `ChainStrip`. `app.py` re-exports `MetricCard` and
  `CurveView` so existing imports keep working.
- `eqforge/tui/app.py` (rewrite composition, keep logic): same backend calls,
  workers, dialogs, event handlers, and widget IDs; new layout and chrome.
- `eqforge/tui/theme.tcss` (rewrite): tokens, rail, cards, chips, tables,
  inputs, dialogs, responsive classes toggled from `on_resize`.
- `docs/tui.md`: update the visual description and keys; no behavior change.

## Verification

- `pytest tests/test_tui.py` passes unchanged, except assertions that are purely
  visual if any (expected: none).
- New `tests/test_tui_render.py`: response/meter renderers produce the requested
  dimensions, gradient colours, axis labels, and handle empty/short data.
- New layout smoke test at 140x44, 100x30, and 90x26: mount, switch all four
  panes, no exceptions, key widgets present.
- Headless screenshot export of all four panes at 140x44 and 90x28; inspect for
  clipping, overlap, misalignment, and unreadable contrast.
- Manual check by Erfan: `eqforge tui` in his Kitty/JetBrains Mono NF setup.
- `make lint` (or the repo's configured linter) passes.

## Left to the builder

- Exact card padding, gaps, and breakpoint behaviour within the stated ranges.
- Gradient stops and the curve's boundary glyph treatment.
- Whether the chain strip lives in the signal card or spans the dashboard width
  at wide sizes.
- Which existing dialogs need wrapper tweaks versus a shared base class.
- Test file organization and any helper fixtures.
