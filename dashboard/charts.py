from __future__ import annotations

_BAR_COLORS = {"path_a": "#ef4444", "path_b": "#22c55e"}
_W, _H = 560, 300


def _bar_svg(label_a: str, val_a: float, label_b: str, val_b: float, title: str) -> str:
    max_val = max(val_a, val_b, 1)
    bar_w = 100
    gap = 60
    pad_l, pad_r, pad_t, pad_b = 50, 30, 50, 50
    chart_w = _W - pad_l - pad_r
    chart_h = _H - pad_t - pad_b
    h_a = int((val_a / max_val) * chart_h)
    h_b = int((val_b / max_val) * chart_h)
    x_a = pad_l + (chart_w - 2 * bar_w - gap) // 2
    x_b = x_a + bar_w + gap

    def bar(x: int, h: int, color: str, label: str, value: float) -> str:
        y = pad_t + chart_h - h
        return (
            f'<rect x="{x}" y="{y}" width="{bar_w}" height="{h}" fill="{color}" rx="4"/>'
            f'<text x="{x + bar_w // 2}" y="{y - 8}" text-anchor="middle" '
            f'fill="#e2e8f0" font-size="14" font-weight="bold">{value:.0f}</text>'
            f'<text x="{x + bar_w // 2}" y="{pad_t + chart_h + 22}" text-anchor="middle" '
            f'fill="#6b7280" font-size="12">{label}</text>'
        )

    return (
        f'<svg viewBox="0 0 {_W} {_H}" xmlns="http://www.w3.org/2000/svg" '
        f'style="width:100%;height:auto">'
        f'<rect width="{_W}" height="{_H}" fill="#1a1d27" rx="8"/>'
        f'<text x="{_W // 2}" y="28" text-anchor="middle" fill="#e2e8f0" '
        f'font-size="15" font-weight="600">{title}</text>'
        + bar(x_a, h_a, _BAR_COLORS["path_a"], label_a, val_a)
        + bar(x_b, h_b, _BAR_COLORS["path_b"], label_b, val_b)
        + '</svg>'
    )


def comparison_table_svg(data: dict) -> str:
    pa = data.get("path_a", {})
    pb = data.get("path_b", {})
    rows = [
        ("Total Decisions", pa.get("total_decisions", 0), pb.get("total_decisions", 0)),
        ("Uncertain Decisions", pa.get("uncertain_decisions", 0), pb.get("uncertain_decisions", 0)),
        ("Deploy Time (hrs)", pa.get("time_to_deploy_hours", 0), pb.get("time_to_deploy_hours", 0)),
        ("Doc Burden (lines)", pa.get("documentation_burden_lines", 0), pb.get("documentation_burden_lines", 0)),
        ("Cognitive Load Index", pa.get("cognitive_load_index", 100), pb.get("cognitive_load_index", 0)),
    ]
    row_h, col_w = 36, 170
    tw = col_w * 3 + 20
    th = 40 + len(rows) * row_h + 20
    lines = [
        f'<svg viewBox="0 0 {tw} {th}" xmlns="http://www.w3.org/2000/svg" '
        f'style="width:100%;height:auto">',
        f'<rect width="{tw}" height="{th}" fill="#1a1d27" rx="8"/>',
        '<text x="10" y="28" fill="#6b7280" font-size="12">Metric</text>',
        f'<text x="{col_w + 10}" y="28" fill="#ef4444" font-size="12" font-weight="600">Path A</text>',
        f'<text x="{col_w * 2 + 10}" y="28" fill="#22c55e" font-size="12" font-weight="600">Path B</text>',
        f'<line x1="0" y1="36" x2="{tw}" y2="36" stroke="#2a2d3a"/>',
    ]
    for i, (label, va, vb) in enumerate(rows):
        y = 40 + i * row_h + 22
        bg = "#0f1117" if i % 2 == 0 else "#1a1d27"
        lines.append(f'<rect x="0" y="{40 + i * row_h}" width="{tw}" height="{row_h}" fill="{bg}"/>')
        lines.append(f'<text x="10" y="{y}" fill="#e2e8f0" font-size="13">{label}</text>')
        lines.append(f'<text x="{col_w + 10}" y="{y}" fill="#ef4444" font-size="13">{va}</text>')
        lines.append(f'<text x="{col_w * 2 + 10}" y="{y}" fill="#22c55e" font-size="13">{vb}</text>')
    lines.append("</svg>")
    return "\n".join(lines)


def cognitive_load_svg(cli_a: float, cli_b: float) -> str:
    return _bar_svg("Path A (Baseline)", cli_a, "Path B (Platform)", cli_b, "Cognitive Load Index")


def decisions_svg(total_a: int, total_b: int) -> str:
    return _bar_svg("Path A", float(total_a), "Path B", float(total_b), "Total Decisions Made")
