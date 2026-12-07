"""Reusable Textual widgets for the Nocturne terminal UI."""
from __future__ import annotations

import time

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Static

from eqforge.tui import palette
from eqforge.tui.render import (render_chain, render_meter, render_response,
                                short_middle)


class MetricCard(Static):
    """A compact label/value/detail card."""

    def __init__(self, label: str, value: str = "—", detail: str = "",
                 **kwargs):
        self._label = label
        self._value = value
        self._detail = detail
        super().__init__("", **kwargs)

    def on_mount(self) -> None:
        self._redraw()

    def on_resize(self) -> None:
        self._redraw()

    def set_metric(self, value: str, detail: str = "") -> None:
        self._value = value
        self._detail = detail
        self._redraw()

    def _redraw(self) -> None:
        text = Text()
        if self.has_class("signal-line"):
            width = self.size.width or 30
            label = self._label.upper()
            line = f"{label}  {self._value}"
            if self._detail:
                candidate = f"{line}  {self._detail}"
                if len(candidate) <= width:
                    line = candidate
            if len(line) > width:
                room = max(6, width - len(label) - 2)
                line = f"{label}  {short_middle(self._value, room)}"
            text.append(line[:width], style=palette.TEXT_MUTED)
            self.update(text)
            return
        text.append(self._label.upper(), style=palette.TEXT_MUTED)
        text.append("\n")
        text.append(self._value, style=f"bold {palette.TEXT}")
        if self._detail:
            text.append("\n")
            text.append(self._detail, style=palette.TEXT_MUTED)
        self.update(text)


class CurveView(Static):
    """A resizable EQ/spectrum curve."""

    def __init__(self, *, title: str = "", **kwargs):
        self._curve: dict = {"freqs": [], "db": []}
        self._title = title
        self._preamp: float | None = None
        self._bands: int | None = None
        super().__init__("", **kwargs)

    def set_curve(self, curve: dict, *, title: str | None = None,
                  preamp_db: float | None = None,
                  filter_count: int | None = None) -> None:
        self._curve = curve
        if title is not None:
            self._title = title
        self._preamp = preamp_db
        self._bands = filter_count
        self._redraw()

    def on_mount(self) -> None:
        self._redraw()

    def on_resize(self) -> None:
        self._redraw()

    def _redraw(self) -> None:
        width = self.size.width or 76
        height = self.size.height or 14
        self.update(render_response(
            self._curve, width=max(34, width), height=max(8, height),
            title=self._title, preamp_db=self._preamp,
            filter_count=self._bands))


class TopBar(Static):
    """One-line status chrome: brand, state dots, active slot, clock."""

    def __init__(self, **kwargs):
        self._runtime: dict = {}
        self._profiles: list[dict] = []
        super().__init__("", **kwargs)

    def set_state(self, runtime: dict, profiles: list[dict] | None = None) -> None:
        self._runtime = runtime or {}
        if profiles is not None:
            self._profiles = profiles
        self.refresh()

    def render(self) -> Text:
        width = self.size.width or 100
        runtime = self._runtime
        rt = runtime.get("rt") or {}
        running = bool(rt.get("running"))
        pipewire = bool((runtime.get("pipewire") or {}).get("available"))
        bypass = bool(runtime.get("bypass"))
        active_id = str(runtime.get("active_profile") or "flat")
        active = _profile_name(self._profiles, active_id)
        slot = str(runtime.get("active_slot") or "A")

        left = Text()
        left.append("◈ ", style=palette.PRIMARY)
        left.append("EQFORGE", style=f"bold {palette.TEXT}")
        left.append("   ")
        left.append("● ", style=palette.PRIMARY if running else palette.DANGER)
        left.append("engine", style=palette.TEXT_MUTED)
        left.append("  ")
        left.append("● ", style=palette.PRIMARY if pipewire else palette.DANGER)
        left.append("pipewire", style=palette.TEXT_MUTED)

        right = f"{time.strftime('%H:%M')}   ?   q"
        centre = f"{active} · SLOT {slot}"
        if bypass:
            centre += " · BYPASS"

        room = width - len(left.plain) - len(right)
        if room >= len(centre) + 2:
            pad = room - len(centre)
            left.append(" " * (pad // 2))
            left.append(centre, style=palette.TEXT)
            left.append(" " * (pad - pad // 2))
        elif room >= 1:
            left.append(" " * room)
        elif width > len(right):
            left.truncate(width - len(right) - 1)
            left.append(" ")
        left.append(right, style=palette.TEXT_DIM)
        if len(left.plain) > width:
            left.truncate(width)
        return left


class KeyBar(Static):
    """Context key hints, doubling as the transient status line."""

    HINTS = {
        "dashboard": "1-4 navigate · b bypass · a A/B · r refresh · ? help · q quit",
        "profiles": "type to search · Enter activate · a A/B · r refresh · ? help",
        "analyze": "enter a path · a A/B · r refresh · ? help · q quit",
        "system": "click controls · r refresh · ? help · q quit",
    }

    def __init__(self, **kwargs):
        self._pane_context = "dashboard"
        self._tone = "primary"
        self.message = ""
        self._timer = None
        super().__init__("", **kwargs)

    def set_context(self, context: str) -> None:
        self._pane_context = context
        self.refresh()

    def set_status(self, message: str, tone: str = "primary") -> None:
        self.message = str(message or "")
        self._tone = tone
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        if self.message and not self.message.endswith("…"):
            self._timer = self.set_timer(4.0, self._clear_status)
        self.refresh()

    def _clear_status(self) -> None:
        self.message = ""
        self._timer = None
        self.refresh()

    def render(self) -> Text:
        width = self.size.width or 100
        if self.message:
            color = palette.DANGER if self._tone == "danger" else palette.PRIMARY
            text = Text(self.message[:width], style=color, no_wrap=True,
                        overflow="crop")
            return text
        hints = self.HINTS.get(self._context, self.HINTS["dashboard"])
        return Text(hints[:width], style=palette.TEXT_DIM, no_wrap=True,
                    overflow="crop")


class NavItem(Static):
    """A focusable, clickable rail row."""

    can_focus = True
    BINDINGS = [
        ("enter", "activate", "Open"),
        ("space", "activate", "Open"),
    ]

    def __init__(self, label: str, glyph: str, pane: str, **kwargs):
        self._label = label
        self._glyph = glyph
        self.pane = pane
        self._compact = False
        super().__init__("", **kwargs)

    def render(self) -> str:
        return self._glyph if self._compact else f"{self._glyph}  {self._label}"

    def set_compact(self, compact: bool) -> None:
        self._compact = compact
        self.refresh()

    def action_activate(self) -> None:
        self.app._show_pane(self.pane)

    def on_click(self, event) -> None:
        self.focus()
        self.app._show_pane(self.pane)
        event.stop()


class NavRail(Vertical):
    """Icon rail with active-capsule navigation and a quiet version footer."""

    def compose(self) -> ComposeResult:
        yield Static("◈ EQFORGE", id="brand")
        yield NavItem("Overview", "◆", "dashboard", id="nav-dashboard",
                      classes="nav active")
        yield NavItem("Profiles", "◈", "profiles", id="nav-profiles",
                      classes="nav")
        yield NavItem("Analyze", "◉", "analyze", id="nav-analyze",
                      classes="nav")
        yield NavItem("System", "◎", "system", id="nav-system", classes="nav")
        yield Static("", id="sidebar-spacer")
        yield Static("", id="rail-status", markup=False)
        yield Static("? help · q quit", id="side-help", classes="muted")

    def set_active(self, pane: str) -> None:
        for item in self.query(NavItem):
            item.set_class(item.pane == pane, "active")

    def set_compact(self, compact: bool) -> None:
        for item in self.query(NavItem):
            item.set_compact(compact)
        try:
            self.query_one("#brand", Static).update(
                "◈" if compact else "◈ EQFORGE")
        except Exception:  # noqa: BLE001 - during shutdown
            pass

    def set_version(self, text: str) -> None:
        try:
            self.query_one("#rail-status", Static).update(text)
        except Exception:  # noqa: BLE001 - during shutdown
            pass


class SlotChip(Static):
    """A/B capsule; click or Enter switches the active slot."""

    can_focus = True
    BINDINGS = [
        ("enter", "activate", "Switch"),
        ("space", "activate", "Switch"),
    ]

    def __init__(self, slot: str, **kwargs):
        self.slot = slot.upper()
        self._name = ""
        self._active = False
        super().__init__("", **kwargs)
        self.styles.width = "auto"

    def set_slot(self, name: str, active: bool) -> None:
        self._name = name or "—"
        self._active = active
        self.refresh()

    def render(self) -> Text:
        label = f" {self.slot} {short_middle(self._name, 9)} "
        style = (f"bold {palette.ON_PRIMARY} on {palette.PRIMARY}"
                 if self._active else
                 f"{palette.TEXT_MUTED} on {palette.SURFACE_ALT}")
        return Text(label, style=style)

    def action_activate(self) -> None:
        self.app._switch_to_slot(self.slot)

    def on_click(self, event) -> None:
        self.focus()
        self.app._switch_to_slot(self.slot)
        event.stop()


def _profile_name(profiles: list[dict], profile_id: str) -> str:
    for profile in profiles:
        if profile.get("id") == profile_id:
            return str(profile.get("name") or profile_id)
    return profile_id


# Re-exported for the app's dashboard updates, which use pure renderers.
__all__ = [
    "CurveView", "KeyBar", "MetricCard", "NavItem", "NavRail", "SlotChip",
    "TopBar", "render_chain", "render_meter",
]
