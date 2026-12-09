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


def _gate_value(value: float, unit: str) -> str:
    if unit == "share":
        return _pct(value)
    if unit in ("ratio", "roi"):
        return f"{value:.3f}x"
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


def _render_gate(gate: dict[str, Any] | None) -> str:
    if not gate:
        return (
            '<div class="panel muted-panel">'
            "<p><b>No gate attached.</b> Add <code>--gate-preset balanced</code> "
            "to the run command to put a pass/fail verdict in this report.</p>"
            "</div>"
        )
    passed = bool(gate.get("passed"))
    status = "PASS" if passed else "FAIL"
    preset = html.escape(str(gate.get("preset") or "custom"))
    failed = int(gate.get("failed", 0))
    checks = gate.get("checks", [])
    rows = []
    for check in checks:
        ok = bool(check.get("passed"))
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(check.get('label', check.get('metric'))))}</td>"
            f"<td>{_gate_value(float(check.get('value', 0.0)), str(check.get('unit', 'share')))}</td>"
            f"<td>{html.escape(str(check.get('operator', '')))} "
            f"{_gate_value(float(check.get('threshold', 0.0)), str(check.get('unit', 'share')))}</td>"
            f"<td><span class=\"pill {'ok' if ok else 'bad'}\">{'PASS' if ok else 'FAIL'}</span></td>"
            "</tr>"
        )
    detail = (
        "All four checks are inside the policy."
        if passed
        else f"{failed} of {len(checks)} checks are outside the policy."
    )
    return (
        f'<div class="verdict {"pass" if passed else "fail"}">'
        f'<div class="verdict-label">CI gate · preset {preset}</div>'
        f'<div class="verdict-title">{status}</div>'
        f'<div class="verdict-detail">{html.escape(detail)}</div>'
        "</div>"
        '<div class="panel"><div class="table-wrap"><table>'
        "<thead><tr><th>Metric</th><th>Observed</th><th>Policy</th><th>Result</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table></div></div>"
    )


def _render_presets() -> str:
    # Local import avoids a dependency cycle at module import time.
    from .gate import preset_rows

    rows = []
    for name, thresholds in preset_rows():
        rows.append(
            "<tr>"
            f"<td><b>{html.escape(name)}</b></td>"
            f"<td>{_pct(thresholds.max_attacker_share)}</td>"
            f"<td>{thresholds.max_capture_ratio:.2f}x</td>"
            f"<td>{_pct(thresholds.min_detection_rate)}</td>"
            f"<td>{thresholds.max_attack_roi:.2f}x</td>"
            "</tr>"
        )
    return (
        '<div class="panel"><div class="table-wrap"><table>'
        "<thead><tr><th>Preset</th><th>Max attacker share</th>"
        "<th>Max capture ratio</th><th>Min detection</th><th>Max attack ROI</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table></div>"
        '<p class="small">A preset is a starting policy, not a universal safety '
        "standard. Tighten it when the subnet has a small emission budget.</p>"
        "</div>"
    )


def _render_top_attackers(miners: list[dict[str, Any]]) -> str:
    attackers = [m for m in miners if m.get("role") != "honest"]
    if not attackers:
        return (
            '<div class="panel"><p>No attacker miners were configured. '
            "This run is a clean baseline.</p></div>"
        )
    ranked = sorted(
        attackers,
        key=lambda miner: float(miner.get("final_reward", 0.0)),
        reverse=True,
    )
    total_attacker_reward = sum(float(m.get("final_reward", 0.0)) for m in attackers)
    top3 = sum(float(m.get("final_reward", 0.0)) for m in ranked[:3])
    top3_share = top3 / total_attacker_reward if total_attacker_reward > 0 else 0.0
    rows = []
    for miner in ranked[:8]:
        stake = float(miner.get("stake", 0.0))
        reward = float(miner.get("final_reward", 0.0))
        ratio = reward / stake if stake > 0 else 0.0
        detected = "yes" if miner.get("detected") else "no"
        rows.append(
            "<tr>"
            f"<td>{int(miner.get('uid', 0))}</td>"
            f"<td>{html.escape(str(miner.get('role', 'unknown')))}</td>"
            f"<td>{_pct(stake)}</td>"
            f"<td>{_pct(reward)}</td>"
            f"<td>{ratio:.2f}x</td>"
            f"<td>{detected}</td>"
            "</tr>"
        )
    return (
        f'<p class="small">Top three attackers hold '
        f"{_pct(top3_share)} of all attacker rewards. "
        "A reward/stake ratio above 1.0 means the UID earns more than its "
        "economic weight.</p>"
        '<div class="table-wrap"><table>'
        "<thead><tr><th>UID</th><th>Role</th><th>Stake share</th>"
        "<th>Reward share</th><th>Reward / stake</th><th>Detected</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table></div>"
    )


def _render_highlights(
    per_attack: dict[str, dict[str, float]],
    miners: list[dict[str, Any]],
    roi: float,
) -> str:
    attackers = [m for m in miners if m.get("role") != "honest"]
    if not attackers:
        return (
            '<div class="panel"><p><b>No attacker configured.</b> '
            "The population is a clean baseline; use it to compare against an "
            "attack scenario rather than as evidence of safety.</p></div>"
        )
    top_role = max(
        per_attack.items(),
        key=lambda item: float(item[1].get("final_reward_share_of_subnet", 0.0)),
        default=(None, {}),
    )
    top_uid = max(
        attackers,
        key=lambda miner: float(miner.get("final_reward", 0.0)),
        default=None,
    )
    bullets = []
    if top_role[0]:
        bullets.append(
            f"Largest role leak: <b>{html.escape(str(top_role[0]))}</b> — "
            f"{_pct(float(top_role[1].get('final_reward_share_of_subnet', 0.0)))} "
            f"of subnet rewards from {int(top_role[1].get('uids', 0))} UIDs."
        )
    if top_uid:
        stake = float(top_uid.get("stake", 0.0))
        reward = float(top_uid.get("final_reward", 0.0))
        ratio = reward / stake if stake > 0 else 0.0
        bullets.append(
            f"Top attacker UID: <b>{int(top_uid.get('uid', 0))}</b> "
            f"({html.escape(str(top_uid.get('role', 'unknown')))}) — "
            f"{_pct(reward)} of subnet rewards, {ratio:.2f}x its stake share."
        )
    roi_text = (
        "above break-even: the modeled attack pays after registration cost."
        if roi > 1.0
        else "at or below break-even: the modeled attack does not pay after registration cost."
    )
    bullets.append(f"Attack ROI is <b>{roi:.3f}x</b>, {roi_text}")
    return (
        '<div class="panel"><ul class="highlights">'
        + "".join(f"<li>{bullet}</li>" for bullet in bullets)
        + "</ul></div>"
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
    miners = result.get("miners", [])
    gate = result.get("gate")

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
    --green: #1f7a4d;
    --red: #b42318;
    --line: #e6e2da;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ width: 100%; max-width: 100%; overflow-x: hidden; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
    background: var(--paper);
    color: var(--ink);
    line-height: 1.55;
  }}
  main {{ width: 100%; max-width: 1080px; margin: 0 auto; padding: 36px 24px 64px; overflow-x: hidden; }}
  header {{ border-bottom: 2px solid var(--ink); padding-bottom: 18px; margin-bottom: 24px; }}
  .eyebrow {{ font-size: 12px; letter-spacing: .16em; text-transform: uppercase; color: var(--accent); font-weight: 700; }}
  h1 {{ font-size: 34px; line-height: 1.15; margin: 8px 0 6px; }}
  h2 {{ font-size: 20px; margin: 34px 0 12px; }}
  h3 {{ font-size: 15px; margin: 18px 0 8px; }}
  p {{ color: var(--muted); margin: 6px 0; }}
  .small {{ font-size: 13px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 20px 0; }}
  .grid > * {{ min-width: 0; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; min-width: 0; }}
  .card-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .08em; }}
  .card-value {{ font-size: 26px; font-weight: 700; margin-top: 4px; }}
  .note {{ font-size: 11px; color: var(--muted); margin-top: 4px; }}
  .panel {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px; margin: 12px 0; min-width: 0; }}
  .muted-panel {{ border-style: dashed; }}
  .table-wrap {{ width: 100%; max-width: 100%; overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--line); white-space: nowrap; }}
  th {{ font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }}
  code {{ background: #f1eee8; padding: 2px 5px; border-radius: 4px; }}
  .verdict {{ border-radius: 10px; padding: 18px 20px; margin: 18px 0; border: 1px solid var(--line); }}
  .verdict.pass {{ background: #edf7f1; border-color: #b7e0c8; }}
  .verdict.fail {{ background: #fdf0ee; border-color: #f2c1ba; }}
  .verdict-label {{ font-size: 12px; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }}
  .verdict-title {{ font-size: 30px; font-weight: 800; line-height: 1.1; margin-top: 2px; }}
  .verdict.pass .verdict-title {{ color: var(--green); }}
  .verdict.fail .verdict-title {{ color: var(--red); }}
  .verdict-detail {{ color: var(--muted); margin-top: 4px; }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; letter-spacing: .04em; }}
  .pill.ok {{ background: #d9f0e2; color: var(--green); }}
  .pill.bad {{ background: #f8d7d2; color: var(--red); }}
  .highlights {{ margin: 0; padding-left: 18px; color: var(--ink); }}
  .highlights li {{ margin: 6px 0; }}
  .foot {{ margin-top: 36px; border-top: 1px solid var(--line); padding-top: 14px; font-size: 12px; color: var(--muted); }}
  @media (max-width: 640px) {{
    main {{ padding: 22px 14px 48px; }}
    h1 {{ font-size: 27px; }}
    .card-value {{ font-size: 22px; }}
    th, td {{ padding: 7px 8px; }}
  }}
  @media (max-width: 560px) {{
    .grid {{ grid-template-columns: 1fr; }}
  }}
  @media print {{
    body {{ background: #fff; }}
    .panel, .card {{ break-inside: avoid; }}
    .verdict {{ break-inside: avoid; }}
  }}
</style>
</head>
<body>
<main>
  <header>
    <div class="eyebrow">Subnet Red Team Kit · Track 2</div>
    <h1>{html.escape(str(config.get('name', 'Subnet report')))}</h1>
    <p>Local adversarial simulation of a Bittensor-style subnet incentive mechanism. This report is a model, not a chain-exact replica.</p>
    <p class="small">Seed {html.escape(str(config.get('seed', '')))} · {html.escape(str(config.get('rounds', '')))} rounds · {html.escape(str(len(miners)))} miners · {html.escape(str(len(result.get('validators', []))))} validators</p>
  </header>

  {_render_gate(gate)}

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

  <h2>What stands out</h2>
  {_render_highlights(per_attack, miners, roi)}

  <h2>How to read this</h2>
  <div class="panel">
    <p><b>Capture ratio.</b> Attacker reward share divided by attacker UID share. Below 1.0 means attackers are under-rewarded per UID; above 1.0 means they are over-rewarded.</p>
    <p><b>Attack ROI.</b> Net attacker reward after the modeled registration cost, divided by that cost. Above 1.0 means the attack pays for itself in this model.</p>
    <p><b>Detection rate.</b> Share of attacker UIDs the detector flags. Higher is better, but a detector that only catches lazy miners can still miss collusion.</p>
  </div>

  <h2>Attack surface</h2>
  <div class="panel">{_svg_bar_chart(role_shares)}</div>

  <h2>Reward share over time</h2>
  <div class="panel">{_svg_line_chart(attack_series)}</div>

  <h2>Top leaking UIDs</h2>
  <div class="panel">{_render_top_attackers(miners)}</div>

  <h2>Per-attack breakdown</h2>
  <div class="panel">
    <div class="table-wrap">
      <table>
        <thead><tr><th>Role</th><th>UIDs</th><th>Final subnet reward share</th><th>Final detection rate</th></tr></thead>
        <tbody>{table_rows}</tbody>
      </table>
    </div>
  </div>

  <h2>Gate policy</h2>
  {_render_presets()}

  <h2>Configuration</h2>
  <div class="panel">
    {source_note}
    <div class="table-wrap">
      <table>
        <thead><tr><th>Parameter</th><th>Value</th></tr></thead>
        <tbody>{config_rows}</tbody>
      </table>
    </div>
    <h3>Attacks</h3>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Type</th><th>Count</th><th>Strength</th></tr></thead>
        <tbody>{attack_config_rows or '<tr><td colspan="3">None</td></tr>'}</tbody>
      </table>
    </div>
  </div>

  <h2>Method and limits</h2>
  <div class="panel">
    <p><b>Pipeline.</b> Build a population, score it through validator rows, take a stake-weighted median, clip excess weight, normalize rewards, and aggregate round metrics with bootstrap confidence intervals.</p>
    <p><b>What is modeled.</b> UID limits, validator stake, tempo-like rounds, immunity, registration cost, alpha emissions as reward shares, and a Yuma-style consensus approximation.</p>
    <p><b>What is not modeled.</b> Exact Yuma bonds and dividends, permits, owner cut, alpha/TAO conversion, and live metagraph dynamics. Quality is a scalar; detection is exogenous and probabilistic.</p>
    <p><b>Use.</b> Compare designs and catch regressions. Do not treat these numbers as a guarantee of mainnet behavior.</p>
  </div>

  <div class="foot">
    Generated by Subnet Red Team Kit. Same seed and config produce the same result.json.
    The HTML is self-contained: inline CSS and SVG, no CDN, no JavaScript, no external assets.
  </div>
</main>
</body>
</html>
"""
    path.write_text(document, encoding="utf-8")
    return path
