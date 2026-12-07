# EQForge TUI "Nocturne" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the EQForge Textual TUI's chrome, layout, and renderers into the Nocturne design without changing its backend behavior, widget IDs, or keyboard contract.

**Architecture:** Add a palette module and pure Rich renderers, move reusable widgets into `widgets.py`, then recompose the four panes and rewrite `theme.tcss`. Existing app logic, workers, dialogs, and handlers stay in place; only their targets and visual output change.

**Tech Stack:** Python 3.10+, Textual 8.2.8, Rich, pytest.

**Spec:** `docs/superpowers/specs/2026-12-06-tui-nocturne-design.md`

## Global Constraints

- Textual `>=8.2,<9` (installed 8.2.8); no new runtime dependencies.
- Keep every test-visible ID, shortcut, and attribute: `#content`, `#dash-active`, `#profile-search`, `#profile-list`, `#activate-profile`, `#analysis-lufs`, `#analysis-spectrum`, `MetricCard._value`, `CurveView._curve`, keys `1 2 3 4 b a r ? q`.
- Preserve backend calls, workers, dialogs, and error handling. No daemon or DSP behavior changes.
- Palette comes from `palette.py` and is mirrored by explicit hexes in `theme.tcss`.
- No green token. Use periwinkle/pink/coral plus labels and glyphs.
- No Nerd Font private-use glyphs. Only geometric/box characters.
- No outer screen frame; the top bar and key bar are flat 1-row strips.
- No commits. Erfan has not asked for any; each task ends with a test checkpoint.
- Do not run the audio engine, daemon, or PipeWire during tests; use `tests/test_tui.py::StubBackend`.

## Review Focus

- A PipeWire sink name longer than the signal card: must middle-truncate with `…`, never wrap or push the card wider.
- Daemon offline or PipeWire unavailable: must show offline/unavailable explicitly, never a success state.
- A 90x26 terminal: all four panes must mount and switch without exceptions or clipped fixed-height rows.
- Empty, one-point, or constant curves: renderers must not crash or divide by zero.
- A backend without `system_overview`/`devices` (the stub): the System pane must still render from the runtime snapshot.

---

### Task 1: Palette and response renderer

**Files:**
- Create: `eqforge/tui/palette.py`
- Rewrite: `eqforge/tui/render.py` (response parts; keep compatibility wrappers)
- Test: `tests/test_tui_render.py`

**Interfaces:**
- Produces: palette constants `BG SURFACE SURFACE_ALT SURFACE_HI BORDER BORDER_HI TEXT TEXT_MUTED TEXT_DIM PRIMARY PRIMARY_HI SECONDARY DANGER ON_PRIMARY` (lowercase hex strings).
- Produces: `render_response(curve: dict, *, width: int = 80, height: int = 14, title: str = "", preamp_db: float | None = None, filter_count: int | None = None) -> Text`.
- Keeps: `render_curve(...)` legacy wrapper, `status_dot(...)`, `level_bar(...)` for the existing app until Task 4.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_tui_render.py
from eqforge.tui import palette
from eqforge.tui.render import render_response, short_middle


def test_palette_matches_erfan_rice():
    assert palette.BG == "#131315"
    assert palette.TEXT == "#e4e2e3"
    assert palette.PRIMARY == "#bec6de"
    assert palette.SECONDARY == "#e2bbdb"
    assert palette.DANGER == "#ffb4ab"


def test_response_draws_area_axes_and_meta():
    curve = {"freqs": [20, 1000, 20000], "db": [6.0, 2.0, -3.0]}
    text = render_response(curve, width=80, height=14, title="RESPONSE",
                           preamp_db=-1.5, filter_count=5)
    lines = text.plain.splitlines()
    assert len(lines) == 14
    assert all(len(line) == 80 for line in lines)
    assert "RESPONSE" in lines[0]
    assert "PREAMP -1.5 DB" in lines[0].upper()
    assert "5 BANDS" in lines[0].upper()
    assert "20" in lines[-1] and "10k" in lines[-1]
    assert "█" in text.plain and ("▀" in text.plain or "▄" in text.plain)


def test_response_survives_empty_and_flat_curves():
    for curve in ({"freqs": [], "db": []},
                  {"freqs": [1000], "db": [0.0]},
                  {"freqs": [20, 20000], "db": [3.0, 3.0]}):
        text = render_response(curve, width=40, height=8)
        assert len(text.plain.splitlines()) == 8


def test_short_middle_keeps_both_ends():
    value = short_middle("alsa_output.pci-0000_00_1f.3.analog-stereo", 22)
    assert len(value) == 22
    assert value.startswith("alsa")
    assert value.endswith("stereo")
    assert "…" in value
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/test_tui_render.py -q`
Expected: FAIL with `ImportError` / missing `render_response`.

- [ ] **Step 3: Create `palette.py`**

Values exactly as the spec table, plus `ON_PRIMARY = "#20202a"`. Add `hex_to_rgb()` and `mix(a: str, b: str, t: float) -> str` helpers; clamp `t` to 0..1.

- [ ] **Step 4: Implement `render_response` and `short_middle`**

Layout: one title row, `height - 2` plot rows, one axis row. Left gutter 7 cells (`+12 ┤`). Plot area `width - 7`. Zero row centered; `ymax = max(12, ceil(peak / 6) * 6)` capped at 18. For each column, sample the curve, fill from zero toward the value with `█`, color by `mix(BORDER, PRIMARY, distance_from_zero / max_distance)`, brighten the boundary cell with `PRIMARY_HI` and draw `▀` above zero / `▄` below. Draw the zero row as `─` in `BORDER` after the fill. Axis labels every 6 dB in `TEXT_DIM`; frequency labels `20 50 100 500 1k 5k 10k 20k` at width >= 64, `20 100 1k 10k` below, dropping collisions. Pad every line to exactly `width`. Title left in `TEXT` bold; meta right in `TEXT_MUTED` as `PREAMP -1.5 DB · 5 BANDS` (omit missing parts). Empty curve: still draw axes and zero line.

- [ ] **Step 5: Keep compatibility wrappers**

`render_curve(curve, width=76, height=14, title="", preamp_db=None, filter_count=None)` delegates to `render_response`. `level_bar` may temporarily delegate to the old code.

- [ ] **Step 6: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_tui_render.py tests/test_tui.py -q`
Expected: PASS (existing TUI tests still green).

---

### Task 2: Meter, chain, and text helpers

**Files:**
- Modify: `eqforge/tui/render.py`
- Test: `tests/test_tui_render.py`

**Interfaces:**
- Produces: `render_meter(lufs: float | None, *, width: int = 28, peak_db: float | None = None, target_lufs: float = -14.0) -> Text`.
- Produces: `render_chain(stages: dict | None, bands: int) -> Text`.
- Produces: `render_slots(active_slot: str, slot_a: str, slot_b: str, names: dict[str, str]) -> Text`.
- `level_bar(...)` delegates to `render_meter`.

- [ ] **Step 1: Write the failing tests**

```python
def test_meter_has_fill_target_and_peak_marker():
    text = render_meter(-23.4, width=24, peak_db=-1.1)
    plain = text.plain
    assert "█" in plain
    assert "┊" in plain              # -14 LUFS target tick
    assert "│" in plain              # peak marker
    assert len(plain) >= 24


def test_meter_handles_missing_loudness():
    assert "█" not in render_meter(None, width=16).plain


def test_chain_marks_enabled_and_disabled_stages():
    text = render_chain({"crossfeed": False, "compressor": False,
                         "limiter": True}, 5)
    plain = text.plain
    assert "GAIN" in plain and "EQ 5" in plain
    assert "XFEED" in plain and "LIMIT" in plain
    assert "→" in plain
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/test_tui_render.py -q`
Expected: FAIL with missing `render_meter` / `render_chain`.

- [ ] **Step 3: Implement the renderers**

Meter maps -70..0 LUFS to the bar, fills with `mix(PRIMARY, SECONDARY, t)` and the last 10% with `DANGER`; target tick `┊` in `SECONDARY`; peak marker `│` in `DANGER`; unfilled cells `░` in `BORDER`. Chain: `GAIN → EQ {bands} → XFEED → LIMIT`, enabled segments `PRIMARY`, disabled `TEXT_DIM` with `OFF` appended where meaningful; separators `TEXT_DIM`. Slots: `A name` / `B name`, active slot `bold ON_PRIMARY on PRIMARY`, inactive `TEXT_MUTED on SURFACE_ALT`; truncate each name to 10 cells with `short_middle`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_tui_render.py tests/test_tui.py -q`
Expected: PASS.

---

### Task 3: Widgets module and app chrome

**Files:**
- Create: `eqforge/tui/widgets.py`
- Modify: `eqforge/tui/app.py` (imports, compose, `_show_pane`, `_set_status`, runtime top bar, resize)
- Test: `tests/test_tui.py` (add two tests), `tests/test_tui_layout.py` (create)

**Interfaces:**
- Produces in `widgets.py`: `MetricCard`, `CurveView`, `TopBar`, `NavItem`, `NavRail`, `KeyBar`.
- `MetricCard(label, value="—", detail="", **kwargs)`, `set_metric(value, detail="")`, `_value`.
- `CurveView(title="", **kwargs)`, `set_curve(curve, *, title=None, preamp_db=None, filter_count=None)`, `_curve`.
- `TopBar.set_state(runtime: dict, profiles: list[dict]) -> None`.
- `NavRail.set_active(pane: str) -> None`, `NavRail.set_compact(compact: bool) -> None`, `NavRail.set_version(text: str) -> None`.
- `KeyBar.set_context(pane: str) -> None`, `KeyBar.set_status(message: str, tone: str = "primary") -> None`, attribute `message: str`.
- `app.py` re-exports `MetricCard` and `CurveView`.
- `NavItem` has `can_focus = True`, `pane` attribute, and click/Enter activation calling `app._show_pane(pane)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_tui.py (add)
def test_chrome_replaces_footer_and_keeps_navigation(isolated_home):
    from eqforge.tui.app import EQForgeApp
    from eqforge.tui.widgets import KeyBar, TopBar

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        assert app.query_one("#topbar", TopBar)
        assert app.query_one("#keybar", KeyBar)
        assert app.query_one("#nav-dashboard").has_class("active")
        assert not app.query("Footer")
        app.query_one("#keybar", KeyBar).set_status("Analyzing song…")
        assert "Analyzing song" in app.query_one("#keybar", KeyBar).render().plain

    run_ui(app, scenario)


def test_layout_smoke_at_wide_and_minimum_sizes(isolated_home):
    from eqforge.tui.app import EQForgeApp

    async def mount(size):
        app = EQForgeApp(backend=StubBackend())
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            for key in "2341":
                await pilot.press(key)
                await pilot.pause()
    for size in ((140, 44), (100, 30), (90, 26)):
        import asyncio
        asyncio.run(mount(size))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/test_tui.py::test_chrome_replaces_footer_and_keeps_navigation -q`
Expected: FAIL (no `#keybar`, Footer still present).

- [ ] **Step 3: Move `MetricCard`/`CurveView` into `widgets.py` and add chrome widgets**

TopBar renders: `◈ EQFORGE`, engine dot (running/idle), PipeWire dot, active profile `· SLOT A` centered, `HH:MM  ?  q` right. KeyBar renders context hints with status right-aligned; status takes precedence, auto-clears after 4 s unless the message ends with `…`. NavRail is 20 cols with `NavItem` rows (`◆ Overview` etc.), a spacer, and a dim version/native footer. `on_click`/Enter call the app.

- [ ] **Step 4: Recompose `EQForgeApp`**

`compose()` yields `TopBar(id="topbar")`, `Horizontal(NavRail(id="sidebar"), ContentSwitcher(id="content", initial="dashboard"))`, `KeyBar(id="keybar")`. Delete `Footer` and `#statusbar`. `_show_pane` updates `NavRail.set_active`, `KeyBar.set_context`, and the existing content switch. `_set_status` writes to KeyBar. `on_resize` toggles `compact-rail` (<120) and `stacked-panes` (<100) classes and calls `NavRail.set_compact`.

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_tui.py tests/test_tui_layout.py -q`
Expected: PASS, including all pre-existing tests.

---

### Task 4: Dashboard pane and signal card

**Files:**
- Modify: `eqforge/tui/app.py` (`DashboardPane`, `_apply_runtime`, `_redraw_dashboard_curve`, add `_switch_to_slot`)
- Modify: `eqforge/tui/widgets.py` (add `SlotChip`)
- Test: `tests/test_tui.py` (add dashboard test)

**Interfaces:**
- `SlotChip(slot: str, **kwargs)`: `slot` attr, click/Enter calls `app._switch_to_slot(slot)`.
- `_switch_to_slot(slot: str) -> None` calls `backend.switch_ab(slot)` and applies the result.
- New IDs: `#dash-chain`, `#dash-peak`, `#slot-a`, `#slot-b`, `#dash-card-response`, `#dash-card-signal`.
- Keep IDs: `#dash-active`, `#dash-sub`, `#dash-meter`, `#dash-route`, `#dash-engine`, `#dash-output`, `#dash-loudness`, `#dash-latency`, `#quick-bypass`, `#quick-ab`, `#quick-engine`, `#dash-curve`.

- [ ] **Step 1: Write the failing test**

```python
def test_dashboard_signal_card_and_slot_click(isolated_home):
    from textual.widgets import Static
    from eqforge.tui.app import EQForgeApp

    backend = StubBackend()
    app = EQForgeApp(backend=backend)

    async def scenario(pilot):
        chain = app.query_one("#dash-chain", Static)
        assert "EQ" in str(chain.render()).upper()
        assert app.query_one("#slot-a") and app.query_one("#slot-b")
        await pilot.click("#slot-b")
        await pilot.pause()
        assert backend.active_slot == "B"
        # Long sink names must not expand or wrap the card.
        app._apply_runtime({**backend.runtime_snapshot(),
                            "default_sink": "alsa_output." + "very-long-" * 6 +
                                            "analog-stereo"})
        value = app.query_one("#dash-output")._value
        assert "…" in value and len(value) <= 28

    run_ui(app, scenario)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_tui.py::test_dashboard_signal_card_and_slot_click -q`
Expected: FAIL (no `#dash-chain`).

- [ ] **Step 3: Recompose `DashboardPane`**

Header row: eyebrow `OVERVIEW` and hero `#dash-active` plus `#dash-sub`. Body `Horizontal(#dash-body)`: left card `#dash-card-response` with `CurveView(#dash-curve)`, right card `#dash-card-signal` with loudness (`#dash-loudness`), meter `#dash-meter`, peak line `#dash-peak`, chain `#dash-chain`, slot chips `#slot-a/#slot-b`, output `#dash-output`, engine/latency metric rows, and three quick buttons. Below: `#dash-route` as a one-line status. No metric strip across the top.

- [ ] **Step 4: Update runtime bindings**

`_apply_runtime` formats `#dash-active`, `#dash-sub`, TopBar state, `#dash-meter` via `render_meter`, `#dash-peak` (`peak -1.1 dB · 1024 fr @ 48 kHz`), and SlotChip labels. `#dash-output` uses `short_middle(sink, 26)`; no sink → `No output`. `_redraw_dashboard_curve` also sets `#dash-chain` via `render_chain(detail["stages"], band_count)`.

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_tui.py -q`
Expected: PASS.

---

### Task 5: Profiles pane

**Files:**
- Modify: `eqforge/tui/app.py` (`ProfilesPane`, `_render_profile_list`, `_redraw_profile_detail`)
- Test: `tests/test_tui.py` (add profile layout test)

**Interfaces:**
- New ID: `#profile-chain`.
- Keep all existing profile IDs and `ListItem.profile_id`.
- List rows become 3 lines: name, `id · built-in/custom`, tags. Selected row uses `SURFACE_HI` plus a 1-cell `PRIMARY` accent bar.

- [ ] **Step 1: Write the failing test**

```python
def test_profile_list_tags_and_detail_chain(isolated_home):
    from textual.widgets import Static
    from eqforge.tui.app import EQForgeApp

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        await pilot.press("2")
        await pilot.pause()
        first = app.query_one("#profile-list").children[0]
        label = str(first.query_one("Label").render())
        assert "warm" in label or "reference" in label
        chain = app.query_one("#profile-chain", Static)
        assert "LIMIT" in str(chain.render()).upper()

    run_ui(app, scenario)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_tui.py::test_profile_list_tags_and_detail_chain -q`
Expected: FAIL (no `#profile-chain`).

- [ ] **Step 3: Recompose and restyle**

`ProfilesPane` keeps the `Horizontal` split: left card `profile-browser` with search, list, count, New/Import/Export/Validate chips; right `VerticalScroll` detail card with name, description, `CurveView`, `#profile-chain`, meta, Activate/Load A/Load B/Duplicate/Delete chips. `_render_profile_list` renders the three-line label with tags joined by ` · ` and owns the accent bar via the item's `-highlight` class. `_redraw_profile_detail` updates `#profile-chain`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_tui.py -q`
Expected: PASS.

---

### Task 6: Analyze and System panes

**Files:**
- Modify: `eqforge/tui/app.py` (`AnalyzePane`, `SystemPane`, `_analysis_done`, `_apply_system`)
- Test: `tests/test_tui.py` (add one test)

**Interfaces:**
- New IDs: `#analysis-file`, `#sys-health`.
- Keep every existing Analyze/System ID, `MetricCard._value`, `CurveView._curve`.
- Advisor severity colors map to palette hexes: `ok/info → PRIMARY`, `warn/action → SECONDARY`, `error → DANGER`, never green/cyan/yellow.

- [ ] **Step 1: Write the failing test**

```python
def test_analysis_file_summary_and_system_health(isolated_home):
    from textual.widgets import Static
    from eqforge.tui.app import EQForgeApp

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        await pilot.press("3")
        await pilot.pause()
        app._analysis_done({
            "path": "/tmp/song.wav",
            "report": {"integrated_lufs": -14.2, "loudness_range_lu": 7.5,
                       "true_peak_db": -1.1, "peak_db": -1.3,
                       "crest_factor_db": 9.0, "duration_s": 12.0,
                       "sample_rate": 48000, "channels": 2,
                       "clipping_events": 0,
                       "spectrum": {"freqs": [100, 1000, 10000],
                                    "db": [-50.0, -42.0, -60.0]}},
            "advice": {"findings": []},
        })
        await pilot.pause()
        assert "song.wav" in str(
            app.query_one("#analysis-file", Static).render())
        await pilot.press("4")
        await pilot.pause()
        assert "offline" in str(
            app.query_one("#sys-health", Static).render()).lower()

    run_ui(app, scenario)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_tui.py::test_analysis_file_summary_and_system_health -q`
Expected: FAIL (no `#analysis-file` / `#sys-health`).

- [ ] **Step 3: Recompose Analyze**

Header with eyebrow/hero and `#analysis-file` summary. Path row with borderless input and primary chip. Metric row stays four `MetricCard`s but styled flat. Body: spectrum card (2fr) + advisor card (1fr). Bottom: target `Select` + Suggest/Save chips. `_analysis_done` writes the basename and duration into `#analysis-file`; RichLog severity uses palette hex markup.

- [ ] **Step 4: Recompose System**

Metric row (daemon/RT/output/native), then `#sys-health` one-line health summary, controls card (chips), devices card (`DataTable`), activity card (`RichLog`, min height 6). `_apply_system` fills `#sys-health` with `daemon online/offline · pipewire available/unavailable · native core/fallback`. Doctor/log colors use palette hexes.

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_tui.py -q`
Expected: PASS.

---

### Task 7: Theme, stylesheet, and visual verification

**Files:**
- Rewrite: `eqforge/tui/theme.tcss`
- Modify: `eqforge/tui/app.py` (`__init__` theme registration)
- Test: `tests/test_tui_render.py` (palette mirror), `tests/test_tui_layout.py` (short sizes)
- Verification: headless SVG/PNG screenshots

**Interfaces:**
- Registers Textual theme `nocturne` with `primary=#bec6de`, `secondary=#e2bbdb`, `warning=#e2bbdb`, `error=#ffb4ab`, `success=#bec6de`, `foreground=#e4e2e3`, `background=#131315`, `surface=#1a1a1f`, `panel=#1a1a1f`, `dark=True`; sets `self.theme = "nocturne"`.
- CSS mirrors every palette hex exactly once or more.

- [ ] **Step 1: Write the failing palette-mirror test**

```python
def test_theme_css_mirrors_palette():
    from pathlib import Path
    css = Path("eqforge/tui/theme.tcss").read_text().lower()
    for name in ("BG", "SURFACE", "SURFACE_ALT", "SURFACE_HI", "BORDER",
                 "BORDER_HI", "TEXT", "TEXT_MUTED", "TEXT_DIM", "PRIMARY",
                 "PRIMARY_HI", "SECONDARY", "DANGER", "ON_PRIMARY"):
        assert getattr(palette, name).lower() in css, name
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_tui_render.py::test_theme_css_mirrors_palette -q`
Expected: FAIL (old Tokyo Night hexes).

- [ ] **Step 3: Rewrite `theme.tcss`**

Sections: screen/bg; flat `#topbar` + bottom rule; `#shell`; `#sidebar` and `NavItem` (1-row, active filled capsule, compact hides labels); `#content` and `.pane`; `.eyebrow/.hero/.sub/.hint`; `.card` (surface, round border, 1-2 padding, 1-cell gaps, no nesting); `.card-title`; dashboard body and signal card; `#dash-meter/#dash-chain/#dash-peak/#dash-route`; `SlotChip` active/inactive; flat `Button` chips with `-primary` filled and `-error` coral text; `Input` borderless with `SURFACE_ALT` and focus `BORDER_HI`; `ListView/ListItem` 3-row selected state with accent bar; `DataTable`; `Select`; `RichLog`; `#keybar`; dialogs and backdrop; `.compact-rail`, `.stacked-panes`, `.short`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_tui_render.py tests/test_tui_layout.py tests/test_tui.py -q`
Expected: PASS.

- [ ] **Step 5: Capture and inspect screenshots**

Use the scratch harness in `terminal-ui-design/references/textual-8-recipes.md` against `StubBackend` at `140x44` and `90x28`, all four panes. Convert with `rsvg-convert -w 1600`. Check: no clipping, no overlap, readable contrast, card gaps, rail state, status line. Fix CSS and repeat.

---

### Task 8: Docs and final verification

**Files:**
- Modify: `docs/tui.md`
- Verify: full TUI suite, render tests, lint, screenshots

- [ ] **Step 1: Update `docs/tui.md`**

Describe Nocturne: palette, rail, response/signal cards, key bar/status behavior, no playback controls, responsive breakpoints. Keep the keys table unchanged.

- [ ] **Step 2: Run the full TUI suite**

Run: `.venv/bin/python -m pytest tests/test_tui.py tests/test_tui_render.py tests/test_tui_layout.py -q`
Expected: PASS.

- [ ] **Step 3: Run lint**

Run: `.venv/bin/python -m pyflakes eqforge/tui tests/test_tui.py tests/test_tui_render.py tests/test_tui_layout.py`
Expected: no new warnings from changed files.

- [ ] **Step 4: Final screenshots**

Export all four panes at `140x44` and `90x28`; state absolute paths for Erfan and inspect them once more for regressions.

- [ ] **Step 5: Report**

Summarize files changed, tests run, screenshot paths, and anything left for Erfan to judge in his real terminal.

## Self-Review Notes

- Spec coverage: palette, no frame, key bar/status, controls not transport, output/rate in signal card, four panes, dialogs, responsive, verification — all mapped to Tasks 1-8.
- Contract coverage: every ID/shortcut/attribute the existing tests pin is named in Global Constraints and preserved by Tasks 3-6.
- Type consistency: `render_response`/`render_meter`/`render_chain`/`short_middle` signatures are used consistently in Tasks 1-4; `MetricCard._value` and `CurveView._curve` remain.
- Review Focus: long sink (Task 4), offline states (Tasks 4/6), 90x26 (Task 3), empty curves (Task 1), missing backend methods (Task 6).
- Proportion: test snippets are assertion-level, not full implementations; render algorithm prose only where the tests do not determine it.
