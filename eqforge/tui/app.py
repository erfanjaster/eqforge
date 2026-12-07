"""EQForge terminal UI.

A full-screen, keyboard-first client for the same profile, analysis and
system services used by the CLI and browser studio.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.css.query import NoMatches
from textual.screen import ModalScreen
from textual.theme import Theme
from textual.widgets import (Button, ContentSwitcher, DataTable, Input, Label,
                            ListItem, ListView, RichLog, Select, Static)

from eqforge.tui import palette
from eqforge.tui.render import render_chain, render_meter, short_middle
from eqforge.tui.widgets import (CurveView, KeyBar, MetricCard, NavRail,
                                 SlotChip, TopBar)

PALETTE = {
    "accent": "#7dcfff",
    "green": "#9ece6a",
    "amber": "#e0af68",
    "red": "#f7768e",
    "muted": "#7d8590",
    "text": "#c0caf5",
}


def _profile_name(profiles: list[dict], profile_id: str) -> str:
    for profile in profiles:
        if profile["id"] == profile_id:
            return str(profile.get("name") or profile_id)
    return profile_id


def _short(text: str, limit: int = 42) -> str:
    text = str(text or "")
    return text if len(text) <= limit else text[: limit - 1] + "…"


class DashboardPane(VerticalScroll):
    def compose(self) -> ComposeResult:
        yield Static("OVERVIEW", classes="eyebrow")
        with Horizontal(classes="hero-row"):
            yield Static("Flat", id="dash-active", classes="hero",
                         markup=False)
            yield Static("Profile-driven smart audio for Linux",
                         id="dash-sub", classes="subtitle", markup=False)
        with Horizontal(id="dash-body"):
            with Vertical(id="dash-card-response", classes="card curve-card"):
                yield Static("RESPONSE", classes="card-title")
                yield CurveView(id="dash-curve", title="ACTIVE PROFILE")
            with Vertical(id="dash-card-signal", classes="card signal-card"):
                yield Static("SIGNAL", classes="card-title")
                yield Static("—", id="dash-now-profile", classes="now-profile",
                             markup=False)
                yield MetricCard("Loudness", id="dash-loudness",
                                 classes="signal-metric")
                yield Static("", id="dash-meter", classes="meter")
                yield Static("", id="dash-peak", classes="micro",
                             markup=False)
                yield Static("", id="dash-chain", classes="chain")
                with Horizontal(id="dash-slots", classes="slot-row"):
                    yield SlotChip("A", id="slot-a")
                    yield SlotChip("B", id="slot-b")
                yield Static("", classes="signal-spacer")
                yield MetricCard("Output", id="dash-output",
                                 classes="signal-line")
                yield MetricCard("Engine", id="dash-engine",
                                 classes="signal-line")
                yield MetricCard("Latency", id="dash-latency",
                                 classes="signal-line")
                with Horizontal(classes="button-row"):
                    yield Button("Toggle bypass", id="quick-bypass",
                                 variant="primary")
                    yield Button("A / B", id="quick-ab")
                    yield Button("Start audio engine", id="quick-engine")
                yield Static("", classes="signal-spacer-bottom")
        yield Static("", id="dash-route", classes="hint", markup=False)


class ProfilesPane(Horizontal):
    def compose(self) -> ComposeResult:
        with Vertical(classes="profile-browser card"):
            yield Static("PROFILE LIBRARY", classes="card-title")
            yield Input(placeholder="Search profiles…", id="profile-search")
            yield ListView(id="profile-list")
            yield Static("", id="profile-count", classes="muted", markup=False)
            with Horizontal(classes="button-row"):
                yield Button("New", id="new-profile")
                yield Button("Import", id="import-profile")
            with Horizontal(classes="button-row"):
                yield Button("Export", id="export-profile")
                yield Button("Validate", id="validate-profile")
        with VerticalScroll(classes="profile-detail card"):
            yield Static("SELECT A PROFILE", id="profile-name",
                         classes="detail-title", markup=False)
            yield Static("", id="profile-description", classes="subtitle",
                         markup=False)
            with Horizontal(classes="button-row"):
                yield Button("Activate", id="activate-profile",
                             variant="primary")
                yield Button("Load A", id="load-a")
                yield Button("Load B", id="load-b")
                yield Button("Duplicate", id="duplicate-profile")
                yield Button("Delete", id="delete-profile", variant="error")
            yield Static("", id="profile-chain", classes="chain")
            yield CurveView(id="profile-curve", title="PROFILE CURVE")
            yield Static("", id="profile-meta", classes="meta", markup=False)


class AnalyzePane(VerticalScroll):
    def compose(self) -> ComposeResult:
        yield Static("ANALYZE", classes="eyebrow")
        with Horizontal(classes="hero-row"):
            yield Static("Measure a file. Find what to fix.", classes="hero",
                         markup=False)
            yield Static("No file loaded", id="analysis-file",
                         classes="subtitle", markup=False)
        with Horizontal(classes="analyze-bar"):
            yield Input(placeholder="Path to WAV, FLAC, MP3…",
                        id="analyze-path")
            yield Button("Analyze", id="analyze-run", variant="primary")
        with Horizontal(classes="metrics"):
            yield MetricCard("Integrated", id="analysis-lufs",
                             classes="metric")
            yield MetricCard("Loudness range", id="analysis-lra",
                             classes="metric")
            yield MetricCard("True peak", id="analysis-peak",
                             classes="metric")
            yield MetricCard("Duration", id="analysis-duration",
                             classes="metric")
        with Horizontal(classes="analysis-grid"):
            with Vertical(classes="card analysis-curve-panel"):
                yield Static("MEASURED SPECTRUM", classes="card-title")
                yield CurveView(id="analysis-spectrum", title="SPECTRUM")
            with Vertical(classes="card advisor-panel"):
                yield Static("SMART ADVISOR", classes="card-title")
                yield RichLog(id="advisor-log", markup=True, wrap=True)
        with Horizontal(classes="suggestion-bar"):
            yield Select(((name, name) for name in
                          ("harman-overear", "flat", "broadcast")),
                         value="harman-overear", id="target-select",
                         allow_blank=False)
            yield Button("Suggest EQ", id="suggest-eq")
            yield Button("Save suggestion", id="save-suggestion",
                         disabled=True)


class SystemPane(VerticalScroll):
    def compose(self) -> ComposeResult:
        yield Static("SYSTEM", classes="eyebrow")
        yield Static("Audio engine and routing", classes="hero-small")
        with Horizontal(classes="metrics"):
            yield MetricCard("Daemon", id="sys-daemon", classes="metric")
            yield MetricCard("RT engine", id="sys-rt", classes="metric")
            yield MetricCard("Output", id="sys-output", classes="metric")
            yield MetricCard("Native core", id="sys-native", classes="metric")
        yield Static("", id="sys-health", classes="micro", markup=False)
        with Horizontal(classes="system-grid"):
            with VerticalScroll(classes="card controls-panel"):
                yield Static("CONTROLS", classes="card-title")
                yield Button("Start / stop RT engine", id="engine-toggle",
                             variant="primary")
                yield Button("Connect streams", id="wire-now")
                yield Button("Toggle auto-wire", id="auto-wire-toggle")
                yield Button("Toggle login autostart", id="autostart-toggle")
                yield Button("Toggle always-on routing",
                             id="always-on-toggle")
                yield Button("Run doctor", id="doctor-run")
                yield Button("Show recent logs", id="logs-show")
                yield Button("Refresh", id="system-refresh")
            with Vertical(classes="card devices-panel"):
                yield Static("OUTPUT DEVICES", classes="card-title")
                yield DataTable(id="devices-table", cursor_type="row")
                yield Static("Select a row and press Enter to make it the "
                             "default output.", classes="hint")
        with Vertical(classes="card log-panel"):
            yield Static("ACTIVITY", classes="card-title")
            yield RichLog(id="system-log", markup=True, wrap=True)


class InputDialog(ModalScreen[dict | None]):
    def __init__(self, title: str, fields: list[tuple[str, str, str]]):
        super().__init__()
        self._title = title
        self._fields = fields

    def compose(self) -> ComposeResult:
        with Container(id="input-dialog"):
            yield Static(self._title, classes="dialog-title")
            for name, label, value in self._fields:
                yield Label(label)
                yield Input(value=value, id=f"field-{name}")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Cancel", id="dialog-cancel")
                yield Button("Save", id="dialog-ok", variant="primary")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "dialog-ok":
            self.dismiss({name: self.query_one(f"#field-{name}", Input).value
                          for name, _, _ in self._fields})
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.dismiss({name: self.query_one(f"#field-{name}", Input).value
                      for name, _, _ in self._fields})


class ConfirmDialog(ModalScreen[bool]):
    def __init__(self, title: str, message: str, confirm: str = "Confirm"):
        super().__init__()
        self._title = title
        self._message = message
        self._confirm = confirm

    def compose(self) -> ComposeResult:
        with Container(id="confirm-dialog"):
            yield Static(self._title, classes="dialog-title")
            yield Static(self._message, classes="dialog-message")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Cancel", id="confirm-cancel")
                yield Button(self._confirm, id="confirm-ok", variant="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "confirm-ok")


class HelpScreen(ModalScreen[None]):
    def compose(self) -> ComposeResult:
        with Container(id="help-dialog"):
            yield Static("KEYBOARD", classes="dialog-title")
            yield Static(
                "1  Dashboard        2  Profiles\n"
                "3  Analyze          4  System\n"
                "b  Toggle bypass    a  Switch A/B\n"
                "r  Refresh          ?  This help\n"
                "q  Quit\n\n"
                "In Profiles: type to search, Enter to activate,\n"
                "or use the buttons to load a slot / duplicate / delete.",
                classes="dialog-message")
            yield Button("Close", id="help-close", variant="primary")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(None)


class TextDialog(ModalScreen[None]):
    def __init__(self, title: str, body: str):
        super().__init__()
        self._title = title
        self._body = body

    def compose(self) -> ComposeResult:
        with Container(id="text-dialog"):
            yield Static(self._title, classes="dialog-title")
            yield Static(self._body, classes="dialog-message", markup=False)
            yield Button("Close", id="text-close", variant="primary")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(None)


class EQForgeApp(App):
    """The EQForge terminal studio."""

    TITLE = "EQForge"
    SUB_TITLE = "Terminal Audio Studio"
    CSS_PATH = "theme.tcss"
    BINDINGS = [
        ("1", "show_dashboard", "Dashboard"),
        ("2", "show_profiles", "Profiles"),
        ("3", "show_analyze", "Analyze"),
        ("4", "show_system", "System"),
        ("b", "toggle_bypass", "Bypass"),
        ("a", "toggle_ab", "A/B"),
        ("r", "refresh", "Refresh"),
        ("question_mark", "help", "Help"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, backend=None):
        super().__init__()
        self.register_theme(Theme(
            name="nocturne",
            primary=palette.PRIMARY,
            secondary=palette.SECONDARY,
            warning=palette.SECONDARY,
            error=palette.DANGER,
            success=palette.PRIMARY,
            accent=palette.PRIMARY,
            foreground=palette.TEXT,
            background=palette.BG,
            surface=palette.SURFACE,
            panel=palette.SURFACE,
            dark=True,
        ))
        self.theme = "nocturne"
        if backend is None:
            from eqforge.tui.backend import TuiBackend
            backend = TuiBackend()
        self.backend = backend
        self.runtime: dict = {}
        self.profiles: list[dict] = []
        self.analysis: dict | None = None
        self.suggestion: dict | None = None
        self.system: dict = {}
        self._selected_profile: str | None = None
        self._profile_cache: dict[str, dict] = {}
        self._dash_profile_id: str | None = None
        self._runtime_busy = False

    # ------------------------------------------------------------- layout --
    def compose(self) -> ComposeResult:
        yield TopBar(id="topbar")
        with Horizontal(id="shell"):
            yield NavRail(id="sidebar")
            with ContentSwitcher(initial="dashboard", id="content"):
                yield DashboardPane(id="dashboard", classes="pane")
                yield ProfilesPane(id="profiles", classes="pane")
                yield AnalyzePane(id="analyze", classes="pane")
                yield SystemPane(id="system", classes="pane")
        yield KeyBar(id="keybar")

    def on_mount(self) -> None:
        self.refresh_profiles()
        self._apply_runtime(self.backend.runtime_snapshot())
        self._redraw_dashboard_curve()
        self.set_interval(1.0, self._tick_runtime)
        self._set_status("Ready · press ? for keyboard shortcuts")

    # ---------------------------------------------------------- navigation --
    def _show_pane(self, name: str) -> None:
        self.query_one("#content", ContentSwitcher).current = name
        self.query_one("#sidebar", NavRail).set_active(name)
        self.query_one("#keybar", KeyBar).set_context(name)
        if name == "system":
            self.refresh_system()
        elif name == "profiles":
            self._redraw_profile_detail()
        elif name == "dashboard":
            self._redraw_dashboard_curve()

    def on_resize(self, event) -> None:
        width = event.size.width
        height = event.size.height
        self.set_class(width < 120, "compact-rail")
        self.set_class(width < 110, "narrow")
        self.set_class(width < 100, "stacked-panes")
        self.set_class(height < 32, "short")
        try:
            self.query_one("#sidebar", NavRail).set_compact(width < 120)
        except Exception:  # noqa: BLE001 - during shutdown
            pass

    def action_show_dashboard(self) -> None:
        self._show_pane("dashboard")

    def action_show_profiles(self) -> None:
        self._show_pane("profiles")

    def action_show_analyze(self) -> None:
        self._show_pane("analyze")

    def action_show_system(self) -> None:
        self._show_pane("system")

    def action_help(self) -> None:
        self.push_screen(HelpScreen())

    def action_refresh(self) -> None:
        current = self.query_one("#content", ContentSwitcher).current
        if current == "system":
            self.refresh_system()
        elif current == "profiles":
            self._profile_cache.clear()
            self.refresh_profiles()
        self._apply_runtime(self.backend.runtime_snapshot())
        self._set_status("Refreshed")

    # ------------------------------------------------------------ runtime --
    def _tick_runtime(self) -> None:
        if self._runtime_busy:
            return
        self._runtime_busy = True
        self._load_runtime_worker()

    @work(thread=True, group="runtime", exclusive=True)
    def _load_runtime_worker(self) -> None:
        try:
            snapshot = self.backend.runtime_snapshot()
        except Exception as exc:  # noqa: BLE001 - keep the UI alive
            self.call_from_thread(self._runtime_failed, str(exc))
            return
        self.call_from_thread(self._apply_runtime, snapshot)

    def _runtime_failed(self, message: str) -> None:
        self._runtime_busy = False
        self._set_status(f"Status unavailable: {message}")

    def _apply_runtime(self, snapshot: dict) -> None:
        self._runtime_busy = False
        merged_runtime = dict(self.runtime)
        merged_runtime.update(snapshot or {})
        self.runtime = merged_runtime
        rt = self.runtime.get("rt") or {}
        native = self.runtime.get("native") or {}
        daemon = bool(self.runtime.get("daemon"))
        running = bool(rt.get("running"))
        bypass = bool(self.runtime.get("bypass"))

        active = str(self.runtime.get("active_profile") or "flat")
        name = _profile_name(self.runtime.get("profiles") or self.profiles,
                             active)
        try:
            self.query_one("#topbar", TopBar).set_state(self.runtime, self.profiles)
            version = self.runtime.get("version") or "1.1.0"
            self.query_one("#sidebar", NavRail).set_version(
                f"v{version}\n" + ("native" if native.get("available")
                                  else "numpy fallback"))
        except NoMatches:
            return
        try:
            self.query_one("#dash-active", Static)
        except NoMatches:
            # ContentSwitcher mounts its initial pane after App.on_mount;
            # the next runtime tick fills the dashboard.
            return
        self.query_one("#dash-active", Static).update(name)
        slot = str(self.runtime.get("active_slot") or "A")
        self.query_one("#dash-now-profile", Static).update(
            f"{name}  ·  slot {slot}")
        self.query_one("#dash-sub", Static).update(
            "Bypass active — audio passes through unchanged"
            if bypass else
            f"{self.runtime.get('slot_a', 'flat')}  /  "
            f"{self.runtime.get('slot_b', 'flat')}")
        self.query_one("#dash-engine", MetricCard).set_metric(
            "Running" if running else "Stopped",
            "daemon online" if daemon else "daemon offline")
        sink = self.runtime.get("default_sink")
        self.query_one("#dash-output", MetricCard).set_metric(
            short_middle(sink or "No output", 26),
            "PipeWire" if (self.runtime.get("pipewire") or {}).get(
                "available") else "PipeWire unavailable")
        momentary = rt.get("momentary_lufs")
        peak = rt.get("peak_db")
        if peak is None:
            peak = rt.get("true_peak_db")
        if peak is None:
            peak = rt.get("out_peak_db")
        if peak is not None and float(peak) < -100:
            peak = None
        self.query_one("#dash-loudness", MetricCard).set_metric(
            "—" if momentary is None else f"{float(momentary):.1f} LUFS",
            "live momentary")
        latency = rt.get("latency_frames")
        rate = rt.get("sample_rate") or 48000
        self.query_one("#dash-latency", MetricCard).set_metric(
            "—" if not latency else f"{1000 * latency / rate:.1f} ms",
            f"{latency or 0} frames @ {rate} Hz")
        meter_width = max(14, min(38,
                         (self.query_one("#dash-meter", Static).size.width or 30) - 2))
        self.query_one("#dash-meter", Static).update(
            render_meter(momentary, width=meter_width, peak_db=peak))
        peak_text = ("peak —" if peak is None
                     else f"peak {float(peak):+.1f} dB")
        self.query_one("#dash-peak", Static).update(
            f"{peak_text} · {latency or 0} fr @ {rate / 1000:.1f} kHz")
        names = {str(p["id"]): str(p.get("name") or p["id"])
                 for p in self.profiles}
        slot_a = str(self.runtime.get("slot_a", "flat"))
        slot_b = str(self.runtime.get("slot_b", "flat"))
        self.query_one("#slot-a", SlotChip).set_slot(
            names.get(slot_a, slot_a), slot.upper() == "A")
        self.query_one("#slot-b", SlotChip).set_slot(
            names.get(slot_b, slot_b), slot.upper() == "B")
        self.query_one("#dash-route", Static).update(
            f"{'bypassed' if bypass else 'processing active'} · "
            f"{'pipewire' if (self.runtime.get('pipewire') or {}).get('available') else 'pipewire unavailable'}"
            f" · {'native' if native.get('available') else 'numpy fallback'}")
        engine_button = self.query_one("#quick-engine", Button)
        engine_button.label = "Stop audio engine" if running \
            else "Start audio engine"
        self.query_one("#quick-bypass", Button).label = \
            "Bypass: ON" if bypass else "Toggle bypass"

        if active != self._dash_profile_id:
            self._dash_profile_id = active
            self._redraw_dashboard_curve()

    def _redraw_dashboard_curve(self) -> None:
        active = str(self.runtime.get("active_profile") or "flat")
        try:
            detail = self._profile_detail(active)
        except Exception:  # noqa: BLE001
            return
        try:
            bands = len(detail["dsp"]["eq"]["filters"])
            preamp = detail["dsp"].get("preamp_db")
            self.query_one("#dash-curve", CurveView).set_curve(
                detail["curve"], title="ACTIVE PROFILE",
                preamp_db=preamp, filter_count=bands)
            self.query_one("#dash-chain", Static).update(
                render_chain(detail.get("stages"), bands))
            tags = " · ".join(str(t) for t in (detail.get("tags") or [])[:3])
            meta = f"{bands} bands"
            if preamp is not None:
                meta += f" · preamp {float(preamp):+.1f} dB"
            if tags:
                meta += f" · {tags}"
            self.query_one("#dash-sub", Static).update(meta)
        except NoMatches:
            pass

    # ----------------------------------------------------------- profiles --
    def _profile_detail(self, profile_id: str) -> dict:
        if profile_id not in self._profile_cache:
            self._profile_cache[profile_id] = self.backend.profile(profile_id)
        return self._profile_cache[profile_id]

    def refresh_profiles(self) -> None:
        self.profiles = self.backend.profiles()
        self._render_profile_list(self.query_one("#profile-search", Input).value)
        self.query_one("#profile-count", Static).update(
            f"{len(self.profiles)} profiles · "
            f"{sum(not p.get('builtin') for p in self.profiles)} custom")

    def _render_profile_list(self, query: str = "") -> None:
        profile_list = self.query_one("#profile-list", ListView)
        profile_list.clear()
        needle = query.strip().lower()
        matches = [p for p in self.profiles
                   if not needle or needle in " ".join((
                       str(p.get("id", "")), str(p.get("name", "")),
                       " ".join(p.get("tags") or []),
                       str(p.get("description", "")))).lower()]
        items = []
        for profile in matches:
            origin = "built-in" if profile.get("builtin") else "custom"
            tags = " · ".join(str(t) for t in (profile.get("tags") or []))
            label = Text()
            label.append(f"{profile.get('name', profile['id'])}\n",
                         style=f"bold {palette.TEXT}")
            label.append(f"{profile['id']} · {origin}\n",
                         style=palette.TEXT_MUTED)
            label.append(tags or "no tags", style=palette.TEXT_MUTED)
            item = ListItem(Label(label))
            item.profile_id = profile["id"]
            items.append(item)
        if items:
            profile_list.extend(items)
            profile_list.index = 0
            self._selected_profile = matches[0]["id"]
            self._redraw_profile_detail()
        else:
            self._selected_profile = None
            self._clear_profile_detail()
        self.query_one("#profile-count", Static).update(
            f"{len(matches)} of {len(self.profiles)} profiles")

    def _clear_profile_detail(self) -> None:
        self.query_one("#profile-name", Static).update("NO MATCHING PROFILE")
        self.query_one("#profile-description", Static).update(
            "Try a different search, or create a profile from the CLI.")
        self.query_one("#profile-meta", Static).update("")
        self.query_one("#profile-chain", Static).update(render_chain({}, 0))
        self.query_one("#profile-curve", CurveView).set_curve(
            {"freqs": [], "db": []}, title="PROFILE CURVE")

    def _redraw_profile_detail(self) -> None:
        if not self._selected_profile:
            return
        try:
            detail = self._profile_detail(self._selected_profile)
        except Exception as exc:  # noqa: BLE001
            self._set_status(f"Cannot load profile: {exc}")
            return
        dsp = detail["dsp"]
        resolved = detail.get("resolved") or {}
        self.query_one("#profile-name", Static).update(
            detail.get("name") or detail["id"])
        description = detail.get("description") or "No description."
        if detail.get("builtin"):
            description += "  ·  Built-in profile"
        self.query_one("#profile-description", Static).update(description)
        stages = detail.get("stages") or {}
        bands = len(dsp["eq"]["filters"])
        tags = ", ".join(detail.get("tags") or []) or "—"
        self.query_one("#profile-chain", Static).update(
            render_chain(stages, bands))
        meta = (
            f"id        {detail['id']}\n"
            f"tags      {tags}\n"
            f"preamp    {dsp.get('preamp_db', 0):+.1f} dB  "
            f"({(resolved.get('preamp') or {}).get('mode', 'auto')})\n"
            f"bands     {bands}"
        )
        self.query_one("#profile-meta", Static).update(meta)
        self.query_one("#profile-curve", CurveView).set_curve(
            detail["curve"], title="PROFILE CURVE",
            preamp_db=dsp.get("preamp_db"), filter_count=bands)

    def _current_profile_id(self) -> str | None:
        """The row that is highlighted now, not a stale queued event."""
        try:
            item = self.query_one("#profile-list", ListView).highlighted_child
        except Exception:  # noqa: BLE001
            item = None
        return getattr(item, "profile_id", None) or self._selected_profile

    def _activate_selected(self, slot: str | None = None) -> None:
        profile_id = self._current_profile_id()
        if not profile_id:
            self.notify("Select a profile first", severity="warning")
            return
        self._selected_profile = profile_id
        try:
            result = self.backend.activate(profile_id, slot)
        except Exception as exc:  # noqa: BLE001
            self.notify(f"Could not activate profile: {exc}", severity="error")
            return
        if isinstance(result, dict):
            merged = dict(self.runtime)
            merged.update(result)
            merged["profiles"] = self.profiles
            self._apply_runtime(merged)
        self._profile_cache.pop(self._selected_profile, None)
        where = f" to slot {slot}" if slot else ""
        self.notify(f"Activated {self._selected_profile}{where}",
                    title="Profile", timeout=2)
        self._set_status(f"Active profile → {self._selected_profile}")

    def _duplicate_selected(self) -> None:
        source = self._current_profile_id()
        if not source:
            return

        def done(values):
            if not values:
                return
            new_id = values["id"].strip()
            if not new_id:
                self.notify("Profile id is required", severity="warning")
                return
            try:
                self.backend.duplicate(source, new_id)
            except Exception as exc:  # noqa: BLE001
                self.notify(f"Duplicate failed: {exc}", severity="error")
                return
            self.refresh_profiles()
            self.notify(f"Created {new_id}", title="Profile")

        self.push_screen(InputDialog("Duplicate profile", [
            ("id", "New profile id", f"{source}.copy"),
        ]), done)

    def _new_profile(self) -> None:
        def done(values):
            if not values:
                return
            profile_id = values["id"].strip()
            if not profile_id:
                self.notify("Profile id is required", severity="warning")
                return
            try:
                self.backend.create_profile(
                    profile_id, values["name"].strip() or profile_id)
            except Exception as exc:  # noqa: BLE001
                self.notify(f"Could not create profile: {exc}",
                            severity="error")
                return
            self._after_profile_change(profile_id, "Created")

        self.push_screen(InputDialog("New profile", [
            ("id", "Profile id", "my-profile"),
            ("name", "Display name", "My Profile"),
        ]), done)

    def _import_profile(self) -> None:
        def done(values):
            if not values:
                return
            path = values["path"].strip()
            if not path:
                self.notify("Choose a profile file to import",
                            severity="warning")
                return
            try:
                result = self.backend.import_profile(
                    str(Path(path).expanduser()),
                    values["id"].strip() or None,
                    values["name"].strip() or None)
            except Exception as exc:  # noqa: BLE001
                self.notify(f"Import failed: {exc}", severity="error")
                return
            self._after_profile_change(result["id"], "Imported")

        self.push_screen(InputDialog("Import profile", [
            ("path", "File path (AutoEQ, REW, APO, CSV, JSON)", ""),
            ("id", "Profile id (optional)", ""),
            ("name", "Display name (optional)", ""),
        ]), done)

    def _export_profile(self) -> None:
        profile_id = self._current_profile_id()
        if not profile_id:
            self.notify("Select a profile first", severity="warning")
            return
        default = Path.cwd() / f"{profile_id}.eqforge.json"

        def done(values):
            if not values:
                return
            dest = values["path"].strip()
            if not dest:
                self.notify("Choose a destination path", severity="warning")
                return
            try:
                result = self.backend.export_profile(
                    profile_id, Path(dest).expanduser())
            except Exception as exc:  # noqa: BLE001
                self.notify(f"Export failed: {exc}", severity="error")
                return
            self.notify(f"Exported to {result['path']}", title="Profile")
            self._set_status(f"Exported {profile_id} → {result['path']}")

        self.push_screen(InputDialog("Export resolved profile", [
            ("path", "Destination", str(default)),
        ]), done)

    def _validate_profile(self) -> None:
        profile_id = self._current_profile_id()
        if not profile_id:
            self.notify("Select a profile first", severity="warning")
            return
        try:
            report = self.backend.validate_profile(profile_id)
        except Exception as exc:  # noqa: BLE001
            self.notify(f"Validation failed: {exc}", severity="error")
            return
        if report["valid"]:
            body = "Valid ✓\n\nThis profile passes schema and safety checks."
            if report["warnings"]:
                body += "\n\nWarnings:\n" + "\n".join(
                    f"• {w}" for w in report["warnings"])
        else:
            body = "Invalid\n\nErrors:\n" + "\n".join(
                f"• {e}" for e in report["errors"])
            if report["warnings"]:
                body += "\n\nWarnings:\n" + "\n".join(
                    f"• {w}" for w in report["warnings"])
        self.push_screen(TextDialog(f"Validate · {profile_id}", body))

    def _after_profile_change(self, profile_id: str, verb: str) -> None:
        self._profile_cache.clear()
        self.refresh_profiles()
        search = self.query_one("#profile-search", Input)
        search.value = profile_id
        self._render_profile_list(profile_id)
        self.notify(f"{verb} {profile_id}", title="Profile")
        self._set_status(f"{verb} {profile_id}")

    def _delete_selected(self) -> None:
        profile_id = self._current_profile_id()
        if not profile_id:
            return
        entry = next((p for p in self.profiles
                      if p["id"] == profile_id), {})
        if entry.get("builtin"):
            self.notify("Built-in profiles cannot be deleted",
                        severity="warning")
            return

        def confirmed(answer: bool) -> None:
            if not answer:
                return
            try:
                self.backend.delete(profile_id)
            except Exception as exc:  # noqa: BLE001
                self.notify(f"Delete failed: {exc}", severity="error")
                return
            self._profile_cache.pop(profile_id, None)
            self.refresh_profiles()
            self.notify(f"Deleted {profile_id}", title="Profile")

        self.push_screen(ConfirmDialog(
            "Delete profile?",
            f"{profile_id} will be removed from your user profiles.",
            "Delete"), confirmed)

    # ------------------------------------------------------------ analysis --
    def _start_analysis(self) -> None:
        path = self.query_one("#analyze-path", Input).value.strip()
        if not path:
            self.notify("Enter an audio file path first", severity="warning")
            return
        if not Path(path).expanduser().is_file():
            self.notify(f"File not found: {path}", severity="error")
            return
        path = str(Path(path).expanduser())
        self._set_status(f"Analyzing {Path(path).name}…")
        self.query_one("#analyze-run", Button).disabled = True
        self._analyze_worker(path)

    @work(thread=True, group="analysis", exclusive=True)
    def _analyze_worker(self, path: str) -> None:
        try:
            result = self.backend.analyze_file(
                path, profile_id=self.runtime.get("active_profile"))
        except Exception as exc:  # noqa: BLE001
            self.call_from_thread(self._analysis_failed, str(exc))
            return
        self.call_from_thread(self._analysis_done, result)

    def _analysis_failed(self, message: str) -> None:
        self.query_one("#analyze-run", Button).disabled = False
        self._set_status("Analysis failed")
        self.notify(message, title="Analysis failed", severity="error",
                    timeout=6)

    def _analysis_done(self, result: dict) -> None:
        self.analysis = result
        self.suggestion = None
        self.query_one("#analyze-run", Button).disabled = False
        self.query_one("#save-suggestion", Button).disabled = True
        report = result["report"]
        source_name = Path(result.get("path", "")).name or "file"
        self.query_one("#analysis-file", Static).update(
            f"{source_name} · {report.get('duration_s', 0):.1f} s · "
            f"{report.get('sample_rate', 0) / 1000:.1f} kHz")
        self.query_one("#analysis-lufs", MetricCard).set_metric(
            f"{report.get('integrated_lufs', -70):.1f} LUFS",
            f"{report.get('sample_rate', 0)} Hz · "
            f"{report.get('channels', 0)} ch")
        self.query_one("#analysis-lra", MetricCard).set_metric(
            f"{report.get('loudness_range_lu', 0):.1f} LU",
            f"crest {report.get('crest_factor_db', 0):.1f} dB")
        self.query_one("#analysis-peak", MetricCard).set_metric(
            f"{report.get('true_peak_db', 0):+.1f} dBTP",
            f"{report.get('clipping_events', 0)} clipping events")
        self.query_one("#analysis-duration", MetricCard).set_metric(
            f"{report.get('duration_s', 0):.1f} s",
            f"peak {report.get('peak_db', 0):+.1f} dBFS")
        spectrum = report.get("spectrum") or {}
        freqs = spectrum.get("freqs") or []
        raw_db = spectrum.get("db") or []
        if freqs and raw_db:
            from statistics import median
            band = [float(v) for f, v in zip(freqs, raw_db)
                    if 250 <= float(f) <= 8000]
            reference = median(band or [float(v) for v in raw_db])
            display_spectrum = {
                "freqs": freqs,
                "db": [float(v) - reference for v in raw_db],
            }
        else:
            display_spectrum = {"freqs": [], "db": []}
        self.query_one("#analysis-spectrum", CurveView).set_curve(
            display_spectrum, title="MEASURED SPECTRUM · RELATIVE")
        log = self.query_one("#advisor-log", RichLog)
        log.clear()
        findings = (result.get("advice") or {}).get("findings") or []
        if not findings:
            log.write(Text("● OK  No issues found.", style=palette.PRIMARY))
        for finding in findings:
            severity = finding.get("severity", "info")
            color = {"ok": palette.PRIMARY, "info": palette.PRIMARY,
                     "warn": palette.SECONDARY, "action": palette.PRIMARY_HI,
                     "error": palette.DANGER}.get(severity, palette.TEXT)
            log.write(Text.assemble(
                (f"● {severity.upper()}  ", color),
                (str(finding.get("message", "")), palette.TEXT)))
            if finding.get("hint"):
                log.write(Text(f"  {finding['hint']}",
                               style=palette.TEXT_MUTED))
        self._set_status(
            f"Analyzed {Path(result.get('path', '')).name} · "
            f"{len(findings)} advisor finding"
            f"{'' if len(findings) == 1 else 's'}")

    def _suggest_eq(self) -> None:
        if not self.analysis:
            self.notify("Analyze a file first", severity="warning")
            return
        target = str(self.query_one("#target-select", Select).value)
        try:
            self.suggestion = self.backend.suggest_eq(
                self.analysis["report"].get("spectrum") or {},
                target=target, max_filters=8)
        except Exception as exc:  # noqa: BLE001
            self.notify(f"Could not suggest EQ: {exc}", severity="error")
            return
        filters = self.suggestion.get("suggested_filters") or []
        deviation = self.suggestion.get("deviation") or {}
        log = self.query_one("#advisor-log", RichLog)
        log.write("")
        log.write(f"[b]Target match: {target}[/b]")
        log.write(f"RMS deviation {deviation.get('rms_deviation_db', 0):.1f} dB"
                  f" · max {deviation.get('max_deviation_db', 0):.1f} dB")
        for band in filters:
            log.write(f"  {band.get('type', 'peak'):10s} "
                      f"{band.get('freq', 0):7.0f} Hz  "
                      f"{band.get('gain_db', 0):+5.1f} dB  "
                      f"Q {band.get('q', 1):.2f}")
        self.query_one("#save-suggestion", Button).disabled = not filters
        self._set_status(f"Suggested {len(filters)} corrective bands")

    def _save_suggestion(self) -> None:
        if not self.suggestion:
            return
        filters = self.suggestion.get("suggested_filters") or []
        if not filters:
            return

        def done(values):
            if not values:
                return
            profile_id = values["id"].strip()
            if not profile_id:
                self.notify("Profile id is required", severity="warning")
                return
            try:
                self.backend.save_suggestion(
                    profile_id, values["name"].strip() or profile_id,
                    filters)
            except Exception as exc:  # noqa: BLE001
                self.notify(f"Could not save: {exc}", severity="error")
                return
            self._profile_cache.pop(profile_id, None)
            self.refresh_profiles()
            self.notify(f"Saved {profile_id}", title="Profile")

        stamp = time.strftime("%m%d-%H%M")
        self.push_screen(InputDialog("Save suggested EQ", [
            ("id", "Profile id", f"auto-match-{stamp}"),
            ("name", "Display name", f"Auto Match {stamp}"),
        ]), done)

    # ------------------------------------------------------------- system --
    def refresh_system(self) -> None:
        if hasattr(self.backend, "system_overview"):
            try:
                self.system = self.backend.system_overview()
            except Exception as exc:  # noqa: BLE001
                self.system = {"error": str(exc)}
        else:
            self.system = {}
        self._apply_system()
        self._refresh_devices()

    def _apply_system(self) -> None:
        rt = self.system.get("rt") or self.runtime.get("rt") or {}
        native = self.system.get("native") or self.runtime.get("native") or {}
        running = bool(rt.get("running"))
        daemon = bool(self.runtime.get("daemon"))
        autostart = self.system.get("autostart") or []
        auto_on = any(u.get("enabled") in ("enabled", "enabled-runtime")
                      for u in autostart)
        always = self.system.get("always_on") or {}
        sink = self.system.get("default_sink") or self.runtime.get(
            "default_sink")
        self.query_one("#sys-daemon", MetricCard).set_metric(
            "Online" if daemon else "Offline",
            "JSON-RPC control" if daemon else "starts on demand")
        self.query_one("#sys-rt", MetricCard).set_metric(
            "Running" if running else "Stopped",
            str(self.system.get("rt_binary") or "rt host not found"))
        self.query_one("#sys-output", MetricCard).set_metric(
            short_middle(sink or "No output", 26),
            "auto-wire on" if self.runtime.get("auto_wire")
            else "auto-wire off")
        self.query_one("#sys-native", MetricCard).set_metric(
            str(native.get("version") or "NumPy"),
            "libeqforge loaded" if native.get("available")
            else "fallback active")
        pipewire = bool((self.runtime.get("pipewire") or {}).get("available"))
        self.query_one("#sys-health", Static).update(
            f"daemon {'online' if daemon else 'offline'} · "
            f"pipewire {'available' if pipewire else 'unavailable'} · "
            f"{'native core' if native.get('available') else 'numpy fallback'}")
        self.query_one("#auto-wire-toggle", Button).label = \
            f"Auto-wire: {'on' if self.runtime.get('auto_wire') else 'off'}"
        self.query_one("#autostart-toggle", Button).label = \
            f"Login autostart: {'on' if auto_on else 'off'}"
        self.query_one("#always-on-toggle", Button).label = \
            f"Always-on: {'on' if always.get('installed') else 'off'}"
        self.query_one("#engine-toggle", Button).label = \
            "Stop RT engine" if running else "Start RT engine"

    def _refresh_devices(self) -> None:
        table = self.query_one("#devices-table", DataTable)
        if not table.columns:
            table.add_columns("Output", "Kind", "Default")
        table.clear()
        if not hasattr(self.backend, "devices"):
            return
        try:
            result = self.backend.devices()
        except Exception as exc:  # noqa: BLE001
            self._log_system(f"[yellow]devices: {exc}[/yellow]")
            return
        default = result.get("default_sink")
        for device in result.get("devices", []):
            if device.get("direction") not in (None, "sink", "output"):
                continue
            node = device.get("node_name") or device.get("name") or ""
            table.add_row(
                _short(device.get("description") or node, 40),
                device.get("kind") or "—",
                "●" if node == default else "",
                key=node or None)

    def _log_system(self, message: str) -> None:
        self.query_one("#system-log", RichLog).write(message)

    def _system_action(self, label: str, fn: Callable[[], Any],
                       refresh: bool = True,
                       on_done: Callable[[Any], None] | None = None) -> None:
        self._set_status(f"{label}…")
        self._log_system(f"[dim]{label}…[/dim]")

        def runner():
            try:
                result = fn()
            except Exception as exc:  # noqa: BLE001
                self.call_from_thread(self._system_failed, label, str(exc))
                return
            self.call_from_thread(self._system_done, label, result, refresh,
                                  on_done)

        self.run_worker(runner, thread=True, group="system")

    def _system_failed(self, label: str, message: str) -> None:
        self._set_status(f"{label} failed")
        self._log_system(f"[red]✗ {label}: {message}[/red]")
        self.notify(message, title=label, severity="error", timeout=6)

    def _system_done(self, label: str, result: Any, refresh: bool,
                     on_done: Callable[[Any], None] | None = None) -> None:
        self._log_system(f"[green]✓ {label}[/green]")
        if isinstance(result, dict):
            for key in ("detail", "hint"):
                if result.get(key):
                    self._log_system(f"  [dim]{result[key]}[/dim]")
        self._set_status(f"{label} complete")
        if on_done is not None:
            on_done(result)
        if refresh:
            self._apply_runtime(self.backend.runtime_snapshot())
            self.refresh_system()

    def _run_doctor(self) -> None:
        def done(result):
            log = self.query_one("#system-log", RichLog)
            log.write("")
            for check in result.get("checks", []):
                status = check.get("status", "WARN")
                color = "green" if status == "PASS" else "yellow"
                log.write(f"[{color}]{status:4s}[/{color}]  "
                          f"{check.get('name', '')}: "
                          f"[dim]{check.get('detail', '')}[/dim]")
                if check.get("hint") and status != "PASS":
                    log.write(f"       [dim]{check['hint']}[/dim]")
            healthy = result.get("healthy")
            log.write("[green]EQForge is healthy ✓[/green]" if healthy else
                      f"[yellow]{result.get('warnings', 0)} warning(s)[/yellow]")
            self._set_status("Doctor complete")

        self._system_action("Doctor", self.backend.doctor,
                            refresh=False, on_done=done)

    def _show_logs(self) -> None:
        def done(result):
            log = self.query_one("#system-log", RichLog)
            log.write("")
            log.write("[b]Real-time host[/b]")
            log.write(result.get("rt") or "(no rt log)")
            log.write("")
            log.write("[b]Daemon[/b]")
            log.write(result.get("daemon") or "(no daemon log)")
            self._set_status("Logs loaded")

        self._system_action("Logs", lambda: self.backend.runtime_log(80),
                            refresh=False, on_done=done)

    # ------------------------------------------------------------- events --
    @on(Button.Pressed)
    def _button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id.startswith("nav-"):
            self._show_pane(button_id[4:])
            return
        actions = {
            "quick-bypass": self.action_toggle_bypass,
            "quick-ab": self.action_toggle_ab,
            "quick-engine": self._toggle_engine,
            "activate-profile": lambda: self._activate_selected(),
            "load-a": lambda: self._activate_selected("A"),
            "load-b": lambda: self._activate_selected("B"),
            "duplicate-profile": self._duplicate_selected,
            "delete-profile": self._delete_selected,
            "validate-profile": self._validate_profile,
            "new-profile": self._new_profile,
            "import-profile": self._import_profile,
            "export-profile": self._export_profile,
            "analyze-run": self._start_analysis,
            "suggest-eq": self._suggest_eq,
            "save-suggestion": self._save_suggestion,
            "engine-toggle": self._toggle_engine,
            "wire-now": lambda: self._system_action(
                "Connect streams", self.backend.wire),
            "auto-wire-toggle": lambda: self._system_action(
                "Auto-wire",
                lambda: self.backend.set_auto_wire(
                    not self.runtime.get("auto_wire"))),
            "autostart-toggle": lambda: self._system_action(
                "Login autostart",
                lambda: self.backend.set_autostart(
                    not self._autostart_enabled())),
            "always-on-toggle": lambda: self._system_action(
                "Always-on routing",
                lambda: self.backend.set_always_on(
                    not bool((self.system.get("always_on") or {}).get(
                        "installed")))),
            "doctor-run": self._run_doctor,
            "logs-show": self._show_logs,
            "system-refresh": self.action_refresh,
        }
        action = actions.get(button_id)
        if action:
            action()

    def _autostart_enabled(self) -> bool:
        return any(u.get("enabled") in ("enabled", "enabled-runtime")
                   for u in (self.system.get("autostart") or []))

    def _toggle_engine(self) -> None:
        running = bool((self.runtime.get("rt") or {}).get("running"))
        self._system_action("Stop RT engine" if running else "Start RT engine",
                            self.backend.stop_rt if running
                            else self.backend.start_rt)

    @on(Input.Changed, "#profile-search")
    def _profile_search_changed(self, event: Input.Changed) -> None:
        self._render_profile_list(event.value)

    @on(Input.Submitted, "#profile-search")
    def _profile_search_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._activate_selected()

    @on(Input.Submitted, "#analyze-path")
    def _analysis_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._start_analysis()

    @on(ListView.Highlighted, "#profile-list")
    def _profile_highlighted(self, event: ListView.Highlighted) -> None:
        if event.item is None:
            return
        # Ignore a queued highlight from a row that a search just removed.
        current = self.query_one("#profile-list", ListView).highlighted_child
        if current is not event.item:
            return
        profile_id = getattr(event.item, "profile_id", None)
        if profile_id:
            self._selected_profile = profile_id
            self._redraw_profile_detail()

    @on(ListView.Selected, "#profile-list")
    def _profile_selected(self, event: ListView.Selected) -> None:
        profile_id = getattr(event.item, "profile_id", None)
        if profile_id:
            self._selected_profile = profile_id
            self._activate_selected()

    @on(DataTable.RowSelected, "#devices-table")
    def _device_selected(self, event: DataTable.RowSelected) -> None:
        node = str(event.row_key.value or "")
        if not node:
            return
        self._system_action("Default output",
                            lambda: self.backend.set_device(node))

    # ------------------------------------------------------------ actions --
    def action_toggle_bypass(self) -> None:
        try:
            result = self.backend.toggle_bypass()
        except Exception as exc:  # noqa: BLE001
            self.notify(f"Bypass failed: {exc}", severity="error")
            return
        merged = dict(self.runtime)
        merged.update(result)
        merged["profiles"] = self.profiles
        self._apply_runtime(merged)
        self.notify(f"Bypass {'on' if self.runtime.get('bypass') else 'off'}",
                    timeout=1.5)

    def action_toggle_ab(self) -> None:
        try:
            result = self.backend.switch_ab()
        except Exception as exc:  # noqa: BLE001
            self.notify(f"A/B switch failed: {exc}", severity="error")
            return
        merged = dict(self.runtime)
        merged.update(result)
        merged["profiles"] = self.profiles
        self._apply_runtime(merged)
        self.notify(f"Slot {self.runtime.get('active_slot')} · "
                    f"{self.runtime.get('active_profile')}", timeout=1.5)

    def _switch_to_slot(self, slot: str) -> None:
        try:
            result = self.backend.switch_ab(slot)
        except Exception as exc:  # noqa: BLE001
            self.notify(f"Slot switch failed: {exc}", severity="error")
            return
        merged = dict(self.runtime)
        merged.update(result)
        merged["profiles"] = self.profiles
        self._apply_runtime(merged)
        self._set_status(f"Slot {slot.upper()} · "
                         f"{self.runtime.get('active_profile')}")

    def action_quit(self) -> None:
        self.exit(0)

    def _set_status(self, message: str) -> None:
        try:
            self.query_one("#keybar", KeyBar).set_status(message)
        except Exception:  # noqa: BLE001 - during shutdown
            pass