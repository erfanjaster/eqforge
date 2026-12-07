"""Nocturne palette — read from Erfan's live Kitty/DMS rice.

Keep this module the single source of truth for colours used by Rich
renderables. ``theme.tcss`` mirrors the same hex values; a test asserts the
mirror stays in sync.
"""
from __future__ import annotations

BG = "#131315"
SURFACE = "#1a1a1f"
SURFACE_ALT = "#212127"
SURFACE_HI = "#2a2a32"
BORDER = "#2e2e37"
BORDER_HI = "#44444f"
TEXT = "#e4e2e3"
TEXT_MUTED = "#9a9aa3"
TEXT_DIM = "#62626c"
PRIMARY = "#bec6de"
PRIMARY_HI = "#d9dff0"
SECONDARY = "#e2bbdb"
DANGER = "#ffb4ab"
ON_PRIMARY = "#20202a"


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    """``#rrggbb`` -> ``(r, g, b)``."""
    value = value.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"expected #rrggbb, got {value!r}")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def mix(a: str, b: str, t: float) -> str:
    """Linear blend between two hex colours, clamped to 0..1."""
    t = max(0.0, min(1.0, float(t)))
    ar, ag, ab = hex_to_rgb(a)
    br, bg, bb = hex_to_rgb(b)
    return "#{:02x}{:02x}{:02x}".format(
        round(ar + (br - ar) * t),
        round(ag + (bg - ag) * t),
        round(ab + (bb - ab) * t),
    )
