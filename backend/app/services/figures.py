"""Research figures as SVG, drawn from the stored snapshot data.

Each figure is a pure function of values in ``snapshot.outputs``; nothing is
sampled from anywhere else. The SVG is print-friendly (white background, dark
axes) and carries its own caption and source note.
"""
from __future__ import annotations

from xml.sax.saxutils import escape

W, H = 860, 520
LEFT, RIGHT, TOP, BOTTOM = 78, 24, 44, 68
PLOT_W = W - LEFT - RIGHT
PLOT_H = H - TOP - BOTTOM
BLUE = "#1f5f99"
ORANGE = "#c46a12"
GREY = "#8a8f96"


def _frame(title: str, x_label: str, y_label: str, note: str = "") -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-label="{escape(title)}">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="{LEFT}" y="26" font-family="Helvetica, Arial, sans-serif" font-size="16" '
        f'font-weight="600" fill="#111111">{escape(title)}</text>',
        f'<rect x="{LEFT}" y="{TOP}" width="{PLOT_W}" height="{PLOT_H}" fill="#fbfbfb" '
        f'stroke="#c9ced4" stroke-width="1"/>',
        f'<text x="{LEFT + PLOT_W / 2:.1f}" y="{H - 22}" text-anchor="middle" '
        f'font-family="Helvetica, Arial, sans-serif" font-size="12" fill="#333333">'
        f'{escape(x_label)}</text>',
        f'<text x="18" y="{TOP + PLOT_H / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {TOP + PLOT_H / 2:.1f})" '
        f'font-family="Helvetica, Arial, sans-serif" font-size="12" fill="#333333">'
        f'{escape(y_label)}</text>',
    ]


def _axes(y_min: float, y_max: float, y_ticks: int = 5) -> list[str]:
    parts = []
    if y_max == y_min:
        y_max = y_min + 1
    for i in range(y_ticks + 1):
        value = y_min + (y_max - y_min) * i / y_ticks
        y = TOP + PLOT_H - PLOT_H * i / y_ticks
        parts.append(
            f'<line x1="{LEFT}" y1="{y:.1f}" x2="{LEFT + PLOT_W}" y2="{y:.1f}" '
            f'stroke="#e6e9ec" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{LEFT - 8}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#555b61">'
            f'{value:g}</text>'
        )
    return parts


def _empty(title: str, message: str) -> bytes:
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-label="{escape(title)}">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="30" y="40" font-family="Helvetica, Arial, sans-serif" font-size="16" '
        f'font-weight="600" fill="#111111">{escape(title)}</text>',
        f'<text x="30" y="80" font-family="Helvetica, Arial, sans-serif" font-size="12" '
        f'fill="#555b61">{escape(message)}</text>',
        "</svg>",
    ]
    return "\n".join(lines).encode("utf-8")


def score_histogram(hist: dict, snapshot_note: str) -> bytes:
    edges = hist.get("bin_edges") or []
    counts = hist.get("counts") or []
    if not edges or not counts:
        return _empty("Distribution of composite scores", "No score histogram is stored for this snapshot.")
    lines = _frame("Distribution of composite scores", "Composite score", "Candidates")
    y_max = max(counts) or 1
    lines += _axes(0, y_max)
    bar_w = PLOT_W / len(counts)
    for i, count in enumerate(counts):
        height = PLOT_H * count / y_max
        x = LEFT + i * bar_w + bar_w * 0.12
        lines.append(
            f'<rect x="{x:.1f}" y="{TOP + PLOT_H - height:.1f}" width="{bar_w * 0.76:.1f}" '
            f'height="{height:.1f}" fill="{BLUE}" fill-opacity="0.8"/>'
        )
    for i in range(0, len(edges), max(1, len(edges) // 6)):
        x = LEFT + PLOT_W * i / max(1, len(edges) - 1)
        lines.append(
            f'<text x="{x:.1f}" y="{TOP + PLOT_H + 16}" text-anchor="middle" '
            f'font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#555b61">'
            f'{edges[i]:.2f}</text>'
        )
    lines.append(
        f'<text x="{LEFT}" y="{H - 6}" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="9" fill="#6b7178">{escape(snapshot_note)}</text>'
    )
    lines.append("</svg>")
    return "\n".join(lines).encode("utf-8")


def score_vs_delta_v(points: list[dict], snapshot_note: str) -> bytes:
    if not points:
        return _empty("Score against minimum delta-v", "No paired score and delta-v values are stored.")
    xs = [p["x"] for p in points]
    ys = [p["y"] for p in points]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = 0.0, max(ys) or 1.0
    lines = _frame("Composite score against minimum mission delta-v",
                   "Minimum delta-v (km/s)", "Composite score")
    lines += _axes(y_min, y_max)
    span_x = (x_max - x_min) or 1.0
    span_y = (y_max - y_min) or 1.0
    for point in points:
        x = LEFT + PLOT_W * (point["x"] - x_min) / span_x
        y = TOP + PLOT_H - PLOT_H * (point["y"] - y_min) / span_y
        colour = ORANGE if point.get("pareto") else BLUE
        lines.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{colour}" fill-opacity="0.75"/>')
    for i in range(6):
        value = x_min + span_x * i / 5
        x = LEFT + PLOT_W * i / 5
        lines.append(
            f'<text x="{x:.1f}" y="{TOP + PLOT_H + 16}" text-anchor="middle" '
            f'font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#555b61">'
            f'{value:.2f}</text>'
        )
    lines.append(f'<circle cx="{LEFT + 10}" cy="{H - 34}" r="3.2" fill="{ORANGE}"/>')
    lines.append(
        f'<text x="{LEFT + 20}" y="{H - 30}" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="10" fill="#333333">Pareto-efficient</text>'
    )
    lines.append(f'<circle cx="{LEFT + 130}" cy="{H - 34}" r="3.2" fill="{BLUE}"/>')
    lines.append(
        f'<text x="{LEFT + 140}" y="{H - 30}" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="10" fill="#333333">Dominated</text>'
    )
    lines.append(
        f'<text x="{LEFT + 240}" y="{H - 30}" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="9" fill="#6b7178">{escape(snapshot_note)}</text>'
    )
    lines.append("</svg>")
    return "\n".join(lines).encode("utf-8")


def monte_carlo_winners(winners: list[dict], simulations: int, snapshot_note: str) -> bytes:
    if not winners:
        return _empty("Monte Carlo winners", "No winner frequencies are stored for this snapshot.")
    lines = _frame("Most frequent winners under Dirichlet weight perturbation",
                   "Top-1 frequency", "Candidate")
    max_freq = max(w.get("frequency") or 0 for w in winners) or 1.0
    row_h = PLOT_H / max(1, len(winners))
    for i, winner in enumerate(winners):
        freq = winner.get("frequency") or 0
        y = TOP + PLOT_H - row_h * (i + 1) + row_h * 0.18
        width = PLOT_W * freq / max_freq
        lines.append(
            f'<rect x="{LEFT}" y="{y:.1f}" width="{width:.1f}" height="{row_h * 0.62:.1f}" '
            f'fill="{BLUE}" fill-opacity="0.82"/>'
        )
        lines.append(
            f'<text x="{LEFT - 8}" y="{y + row_h * 0.48:.1f}" text-anchor="end" '
            f'font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#333333">'
            f'{escape(str(winner.get("des") or "—"))}</text>'
        )
        lines.append(
            f'<text x="{LEFT + width + 6:.1f}" y="{y + row_h * 0.48:.1f}" '
            f'font-family="Helvetica, Arial, sans-serif" font-size="10" fill="#555b61">'
            f'{freq:.3f}</text>'
        )
    lines.append(
        f'<text x="{LEFT}" y="{H - 12}" font-family="Helvetica, Arial, sans-serif" font-size="9" '
        f'fill="#6b7178">{escape(snapshot_note)} ({simulations:,} simulations)</text>'
    )
    lines.append("</svg>")
    return "\n".join(lines).encode("utf-8")


def render(name: str, snapshot) -> bytes:
    outputs = snapshot.outputs or {}
    figures = outputs.get("figures") or {}
    note = (
        f"Source: research snapshot {snapshot.uid} · dataset {snapshot.dataset_uid} · "
        f"framework {snapshot.software_version}"
    )
    if name == "score_histogram":
        return score_histogram(figures.get("score_histogram") or {}, note)
    if name == "score_vs_delta_v":
        return score_vs_delta_v(figures.get("score_vs_delta_v") or [], note)
    if name == "monte_carlo_winners":
        mc = outputs.get("monte_carlo") or {}
        return monte_carlo_winners(figures.get("monte_carlo_winners") or [],
                                   int(mc.get("simulations") or 0), note)
    raise LookupError(f"unknown figure '{name}'")
