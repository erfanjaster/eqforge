"""Pure Rich renderers for the Nocturne terminal UI.

These functions know nothing about Textual widgets, which keeps them cheap to
test and lets the widgets redraw only when their data changes.
"""
from __future__ import annotations

import math

from rich.text import Text

from eqforge.tui import palette

# Kept for callers that imported the old names.
ACCENT = palette.PRIMARY
GREEN = palette.PRIMARY
MUTED = palette.TEXT_MUTED
GRID = palette.BORDER
TEXT = palette.TEXT


def _sample(values: list[float], position: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return float(values[0])
    position = max(0.0, min(position, len(values) - 1))
    lo = int(math.floor(position))
    hi = min(lo + 1, len(values) - 1)
    frac = position - lo
    return float(values[lo]) * (1.0 - frac) + float(values[hi]) * frac


def short_middle(text: str, limit: int) -> str:
    """Truncate from the middle so both identifying ends survive."""
    value = str(text or "")
    limit = max(1, int(limit))
    if len(value) <= limit:
        return value
    if limit <= 3:
        return value[:limit]
    keep = limit - 1
    front = (keep + 1) // 2
    back = keep - front
    return value[:front] + "…" + (value[-back:] if back else "")


def _pad_line(parts: list[tuple[str, str]], width: int) -> Text:
    text = Text()
    used = 0
    for value, style in parts:
        if used >= width:
            break
        value = value[: width - used]
        text.append(value, style=style)
        used += len(value)
    if used < width:
        text.append(" " * (width - used))
    return text


def render_response(curve: dict, *, width: int = 80, height: int = 14,
                    title: str = "", preamp_db: float | None = None,
                    filter_count: int | None = None) -> Text:
    """Render a log-frequency EQ response as a filled terminal plot.

    One title row, ``height - 2`` plot rows, one combined axis/label row.
    Positive and negative halves get independent scales so the zero line is
    always exactly centred.
    """
    width = max(34, int(width))
    height = max(8, int(height))
    values = [float(v) for v in (curve.get("db") or [])]
    peak = max((abs(v) for v in values), default=0.0)
    ymax = min(18.0, max(12.0, math.ceil((peak + 0.05) / 6.0) * 6.0))

    gutter = 7
    plot_w = max(20, width - gutter)
    plot_h = max(4, height - 2)
    zero_row = (plot_h - 1) // 2
    above = zero_row
    below = plot_h - 1 - zero_row

    def row_for(value: float) -> int:
        value = max(-ymax, min(ymax, float(value)))
        if value >= 0:
            return zero_row - int(round(value / ymax * above)) if above else zero_row
        return zero_row + int(round((-value) / ymax * below)) if below else zero_row

    rows = [[(" ", palette.TEXT) for _ in range(plot_w)]
            for _ in range(plot_h)]
    for x in range(plot_w):
        rows[zero_row][x] = ("─", palette.BORDER)

    if values:
        for x in range(plot_w):
            pos = x * (len(values) - 1) / max(plot_w - 1, 1)
            y = row_for(_sample(values, pos))
            if y == zero_row:
                continue
            step = 1 if y > zero_row else -1
            for yy in range(zero_row + step, y, step):
                span = max(above, below, 1)
                rows[yy][x] = (
                    "█",
                    palette.mix(palette.BORDER, palette.PRIMARY,
                                abs(yy - zero_row) / span),
                )
            rows[y][x] = ("▄" if y > zero_row else "▀", palette.PRIMARY_HI)

    # Axis labels sit on the nearest row to each 6 dB grid line.
    label_rows: dict[int, int] = {}
    for db in range(-int(ymax), int(ymax) + 1, 6):
        row = row_for(db)
        if 0 <= row < plot_h and row not in label_rows:
            label_rows[row] = db
    label_rows.setdefault(zero_row, 0)

    out = Text(no_wrap=True, overflow="crop")

    title_text = title.strip()
    meta_bits: list[str] = []
    if preamp_db is not None:
        meta_bits.append(f"PREAMP {preamp_db:+.1f} DB")
    if filter_count is not None:
        suffix = "" if filter_count == 1 else "S"
        meta_bits.append(f"{filter_count} BAND{suffix}")
    meta = " · ".join(meta_bits)
    if meta and title_text:
        gap = width - len(title_text) - len(meta)
        if gap >= 1:
            line = title_text + " " * gap + meta
        else:
            keep = max(0, width - len(meta) - 1)
            line = title_text[:keep] + " " + meta
    elif meta:
        line = meta
    else:
        line = title_text
    out.append_text(_pad_line([(line, f"bold {palette.TEXT}")], width))
    out.append("\n")

    for row_index in range(plot_h):
        if row_index in label_rows:
            db = label_rows[row_index]
            core = "0" if db == 0 else f"{db:+.0f}"
            prefix = f" {core:>4} ┤"
        else:
            prefix = "      ┤"
        out.append(prefix, style=palette.TEXT_DIM)
        for char, style in rows[row_index]:
            out.append(char, style=style)
        out.append("\n")

    axis: list[tuple[str, str]] = [("─", palette.BORDER)] * plot_w
    candidates = ((20, "20"), (50, "50"), (100, "100"), (500, "500"),
                  (1000, "1k"), (5000, "5k"), (10000, "10k"), (20000, "20k"))
    if plot_w < 64:
        candidates = ((20, "20"), (100, "100"), (1000, "1k"), (10000, "10k"))
    occupied: list[tuple[int, int]] = []
    for freq, label in candidates:
        x = int(round((math.log10(freq) - math.log10(20))
                      / (math.log10(20000) - math.log10(20))
                      * (plot_w - 1)))
        start = max(0, min(plot_w - len(label), x - len(label) // 2))
        end = start + len(label)
        if any(not (end + 1 <= a or start - 1 >= b) for a, b in occupied):
            continue
        for offset, char in enumerate(label):
            axis[start + offset] = (char, palette.TEXT_MUTED)
        occupied.append((start, end))

    out.append("      └", style=palette.BORDER)
    for char, style in axis:
        out.append(char, style=style)
    return out


def render_curve(curve: dict, *, width: int = 76, height: int = 14,
                 title: str = "", preamp_db: float | None = None,
                 filter_count: int | None = None) -> Text:
    """Compatibility wrapper for the pre-Nocturne callers."""
    return render_response(curve, width=width, height=height, title=title,
                           preamp_db=preamp_db, filter_count=filter_count)


def render_meter(lufs: float | None, *, width: int = 28,
                 peak_db: float | None = None,
                 target_lufs: float = -14.0) -> Text:
    """Horizontal loudness bar with a target tick and peak hold marker."""
    width = max(8, int(width))

    def position(db: float) -> int:
        db = max(-70.0, min(0.0, float(db)))
        return int(round((db + 70.0) / 70.0 * (width - 1)))

    filled = 0 if lufs is None else int(
        round((max(-70.0, min(0.0, float(lufs))) + 70.0) / 70.0 * width))
    target_x = position(target_lufs)
    peak_x = position(peak_db) if peak_db is not None else None

    text = Text()
    text.append("▕", style=palette.TEXT_MUTED)
    for i in range(width):
        t = i / max(width - 1, 1)
        if i < filled:
            color = (palette.DANGER if t >= 0.9
                     else palette.mix(palette.PRIMARY, palette.SECONDARY, t / 0.9))
            char = "█"
        else:
            color = palette.BORDER
            char = "░"
        if i == target_x:
            char, color = "┊", palette.SECONDARY
        if peak_x is not None and i == peak_x:
            char, color = "│", palette.DANGER
        text.append(char, style=color)
    text.append("▏", style=palette.TEXT_MUTED)
    return text


def render_chain(stages: dict | None, bands: int) -> Text:
    """One-line processing chain with enabled stages lit."""
    stages = stages or {}
    text = Text()

    def stage(label: str, enabled: bool) -> None:
        text.append(label if enabled else f"{label} OFF",
                    style=palette.PRIMARY if enabled else palette.TEXT_MUTED)

    def arrow() -> None:
        text.append(" → ", style=palette.TEXT_DIM)

    stage("GAIN", True)
    arrow()
    stage(f"EQ {bands}", True)
    if stages.get("compressor"):
        arrow()
        stage("COMP", True)
    if stages.get("convolver"):
        arrow()
        stage("CONV", True)
    arrow()
    stage("XFEED", bool(stages.get("crossfeed")))
    arrow()
    stage("LIMIT", bool(stages.get("limiter", True)))
    return text


def render_slots(active_slot: str, slot_a: str, slot_b: str,
                 names: dict[str, str]) -> Text:
    """Two filled A/B capsules; the active slot uses the accent fill."""
    text = Text()
    for slot, profile_id in (("A", slot_a), ("B", slot_b)):
        label = short_middle(names.get(profile_id, profile_id), 10)
        active = slot == active_slot.upper()
        style = (f"bold {palette.ON_PRIMARY} on {palette.PRIMARY}"
                 if active else
                 f"{palette.TEXT_MUTED} on {palette.SURFACE_ALT}")
        if text:
            text.append(" ")
        text.append(f" {slot} {label} ", style=style)
    return text


def level_bar(lufs: float | None, *, width: int = 28,
              peak_db: float | None = None) -> Text:
    """Legacy loudness bar; the dashboard uses ``render_meter``."""
    return render_meter(lufs, width=width, peak_db=peak_db)


def status_dot(ok: bool, label: str, *, warn: bool = False) -> Text:
    color = palette.SECONDARY if warn else (palette.PRIMARY if ok else palette.DANGER)
    return Text.assemble(("● ", color), (label, palette.TEXT))
