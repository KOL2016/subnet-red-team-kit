"""JSON and self-contained HTML report generation."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any


def _pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def _num(value: float) -> str:
    return f"{value:.4f}"


def _svg_bar_chart(data: dict[str, float], width: int = 720, height: int = 280) -> str:
    if not data:
        return "<p>No attack data.</p>"
    max_value = max(max(data.values()), 1e-9)
    pad_left = 110
    pad_right = 80
    pad_top = 30
    pad_bottom = 50
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom
    bar_h = max(8, chart_h / max(1, len(data)) * 0.58)
    gap = chart_h / max(1, len(data))
    colors = ["#ff6b35", "#f7c59f", "#7a9e9f", "#4a7c8c", "#2d3142", "#b0c4b1"]
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Attack reward share">',
        f'<text x="{pad_left}" y="18" font-size="14" fill="#2d3142">Final reward share by role</text>',
        f'<line x1="{pad_left}" y1="{pad_top + chart_h}" x2="{width - pad_right}" y2="{pad_top + chart_h}" stroke="#d9d9d9" />',
    ]
    for i, (label, value) in enumerate(sorted(data.items(), key=lambda kv: kv[1], reverse=True)):
        y = pad_top + i * gap + (gap - bar_h) / 2
        w = max(2, chart_w * value / max_value)
        color = colors[i % len(colors)]
        parts.append(
            f'<rect x="{pad_left}" y="{y:.2f}" width="{w:.2f}" height="{bar_h:.2f}" fill="{color}" rx="3" />'
        )
        parts.append(
            f'<text x="{pad_left - 8}" y="{y + bar_h * 0.72:.2f}" text-anchor="end" font-size="12" fill="#2d3142">{html.escape(label)}</text>'
        )
        parts.append(
            f'<text x="{pad_left + w + 6:.2f}" y="{y + bar_h * 0.72:.2f}" font-size="12" fill="#2d3142">{_pct(value)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _svg_line_chart(series: list[float], width: int = 720, height: int = 220) -> str:
    if not series:
        return "<p>No round data.</p>"
    pad_left = 50
    pad_right = 20
    pad_top = 30
    pad_bottom = 40
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom
    max_value = max(max(series), 1e-9)
    points = []
    for i, value in enumerate(series):
        x = pad_left + chart_w * i / max(1, len(series) - 1)
        y = pad_top + chart_h * (1 - value / max_value)
        points.append(f"{x:.2f},{y:.2f}")
    polyline = " ".join(points)
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Attacker reward share over rounds">',
        f'<text x="{pad_left}" y="18" font-size="14" fill="#2d3142">Attacker reward share over rounds</text>',
        f'<line x1="{pad_left}" y1="{pad_top + chart_h}" x2="{width - pad_right}" y2="{pad_top + chart_h}" stroke="#d9d9d9" />',
        f'<polyline fill="none" stroke="#ff6b35" stroke-width="2.5" points="{polyline}" />',
        f'<text x="{pad_left}" y="{height - 10}" font-size="11" fill="#666">round 0</text>',
        f'<text x="{width - pad_right}" y="{height - 10}" text-anchor="end" font-size="11" fill="#666">round {len(series) - 1}</text>',
        f'<text x="{pad_left - 8}" y="{pad_top + 10}" text-anchor="end" font-size="11" fill="#666">{_pct(max_value)}</text>',
        "</svg>",
    ]
    return "".join(parts)


def _summary_card(label: str, value: str, note: str = "") -> str:
    note_html = f'<div class="note">{html.escape(note)}</div>' if note else ""
    return (
        '<div class="card">'
        f'<div class="card-label">{html.escape(label)}</div>'
        f'<div class="card-value">{html.escape(value)}</div>'
        f"{note_html}"
        "</div>"
    )


def write_json(result: dict[str, Any], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def write_html(result: dict[str, Any], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    summary = result.get("summary", {})
    config = result.get("config", {})
    rounds = result.get("rounds", [])
    per_attack = result.get("per_attack", {})

    attacker_share = summary.get("attacker_reward_share", {}).get("mean", 0.0)
    honest_share = summary.get("honest_reward_share", {}).get("mean", 0.0)
    capture = summary.get("capture_ratio", {}).get("mean", 0.0)
    gini_value = summary.get("gini", {}).get("mean", 0.0)
    detection = summary.get("detection_rate", {}).get("mean", 0.0)
    false_positive = summary.get("false_positive_rate", {}).get("mean", 0.0)
    deviation = summary.get("consensus_deviation", {}).get("mean", 0.0)
    roi = summary.get("attack_roi", {}).get("mean", 0.0)

    attack_series = [float(r.get("attacker_reward_share", 0.0)) for r in rounds]
    role_shares = {
        role: float(stats.get("final_reward_share_of_subnet", 0.0))
        for role, stats in per_attack.items()
    }

    rows = []
    for role, stats in sorted(per_attack.items(), key=lambda kv: kv[1].get("uids", 0), reverse=True):
        rows.append(
            "<tr>"
            f"<td>{html.escape(role)}</td>"
            f"<td>{int(stats.get('uids', 0))}</td>"
            f"<td>{_pct(float(stats.get('final_reward_share_of_subnet', 0.0)))}</td>"
            f"<td>{_pct(float(stats.get('final_detection_rate', 0.0)))}</td>"
            "</tr>"
        )
    table_rows = "".join(rows) or '<tr><td colspan="4">No attackers configured.</td></tr>'

    config_rows = "".join(
        f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>"
        for k, v in config.items()
        if k not in ("attacks", "miner_stakes", "validator_stakes")
    )
    attack_config_rows = "".join(
        f"<tr><td>{html.escape(str(a.get('type')))}</td><td>{html.escape(str(a.get('count')))}</td><td>{html.escape(str(a.get('strength')))}</td></tr>"
        for a in config.get("attacks", [])
    )
    stake_source = config.get("stake_source")
    source_note = (
        f"<p><b>Stake source:</b> {html.escape(str(stake_source))}</p>"
        if stake_source
        else ""
    )

    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Subnet Red Team Kit — {html.escape(str(config.get('name', 'report')))}</title>
<style>
  :root {{
    --ink: #2d3142;
    --muted: #667085;
    --paper: #fbfaf7;
    --card: #ffffff;
    --accent: #ff6b35;
    --line: #e6e2da;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
    background: var(--paper);
    color: var(--ink);
    line-height: 1.55;
  }}
  main {{ max-width: 1080px; margin: 0 auto; padding: 36px 24px 64px; }}
  header {{ border-bottom: 2px solid var(--ink); padding-bottom: 18px; margin-bottom: 24px; }}
  .eyebrow {{ font-size: 12px; letter-spacing: .16em; text-transform: uppercase; color: var(--accent); font-weight: 700; }}
  h1 {{ font-size: 34px; line-height: 1.15; margin: 8px 0 6px; }}
  h2 {{ font-size: 20px; margin: 34px 0 12px; }}
  p {{ color: var(--muted); margin: 6px 0; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 20px 0; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; }}
  .card-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .08em; }}
  .card-value {{ font-size: 26px; font-weight: 700; margin-top: 4px; }}
  .note {{ font-size: 11px; color: var(--muted); margin-top: 4px; }}
  .panel {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px; margin: 12px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--line); }}
  th {{ font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }}
  code {{ background: #f1eee8; padding: 2px 5px; border-radius: 4px; }}
  .foot {{ margin-top: 36px; border-top: 1px solid var(--line); padding-top: 14px; font-size: 12px; color: var(--muted); }}
</style>
</head>
<body>
<main>
  <header>
    <div class="eyebrow">Subnet Red Team Kit · Track 2</div>
    <h1>{html.escape(str(config.get('name', 'Subnet report')))}</h1>
    <p>Local adversarial simulation of a Bittensor-style subnet incentive mechanism. This report is a model, not a chain-exact replica.</p>
  </header>

  <section class="grid">
    {_summary_card("Attacker reward share", _pct(attacker_share), "mean across rounds")}
    {_summary_card("Honest reward share", _pct(honest_share), "mean across rounds")}
    {_summary_card("Capture ratio", f"{capture:.3f}×", "attacker reward share / attacker UID share")}
    {_summary_card("Gini", _num(gini_value), "reward inequality across miners")}
    {_summary_card("Detection rate", _pct(detection), "detected attackers / all attackers")}
    {_summary_card("False positive rate", _pct(false_positive), "detected honest / all honest")}
    {_summary_card("Consensus deviation", _num(deviation), "stake-weighted mean absolute deviation")}
    {_summary_card("Attack ROI", f"{roi:.3f}×", "net attacker reward / registration cost")}
  </section>

  <h2>Attack surface</h2>
  <div class="panel">{_svg_bar_chart(role_shares)}</div>

  <h2>Reward share over time</h2>
  <div class="panel">{_svg_line_chart(attack_series)}</div>

  <h2>Per-attack breakdown</h2>
  <div class="panel">
    <table>
      <thead><tr><th>Role</th><th>UIDs</th><th>Final subnet reward share</th><th>Final detection rate</th></tr></thead>
      <tbody>{table_rows}</tbody>
    </table>
  </div>

  <h2>Configuration</h2>
  <div class="panel">
    {source_note}
    <table>
      <thead><tr><th>Parameter</th><th>Value</th></tr></thead>
      <tbody>{config_rows}</tbody>
    </table>
    <h3>Attacks</h3>
    <table>
      <thead><tr><th>Type</th><th>Count</th><th>Strength</th></tr></thead>
      <tbody>{attack_config_rows or '<tr><td colspan="3">None</td></tr>'}</tbody>
    </table>
  </div>

  <div class="foot">
    Generated by Subnet Red Team Kit. Model assumptions: stake-weighted median with excess-weight clipping;
    quality is a latent score; detection is probabilistic; registration cost is a per-UID hurdle.
    Do not treat these numbers as a guarantee of mainnet behavior.
  </div>
</main>
</body>
</html>
"""
    path.write_text(document, encoding="utf-8")
    return path
