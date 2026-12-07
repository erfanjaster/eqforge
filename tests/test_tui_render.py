"""Pure renderer and palette tests for the Nocturne TUI."""
from __future__ import annotations

from eqforge.tui import palette
from eqforge.tui.render import (render_chain, render_meter, render_response,
                                short_middle)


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


def test_theme_css_mirrors_palette():
    from pathlib import Path
    css = Path("eqforge/tui/theme.tcss").read_text().lower()
    for name in ("BG", "SURFACE", "SURFACE_ALT", "SURFACE_HI", "BORDER",
                 "BORDER_HI", "TEXT", "TEXT_MUTED", "TEXT_DIM", "PRIMARY",
                 "PRIMARY_HI", "SECONDARY", "DANGER", "ON_PRIMARY"):
        assert getattr(palette, name).lower() in css, name
