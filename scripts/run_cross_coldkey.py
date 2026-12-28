#!/usr/bin/env python3
"""Run the cross-coldkey duplicate-submission scenario and write JSON + Markdown."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from redteam.coldkey import render_markdown, run_cross_coldkey_scenario  # noqa: E402
from redteam.config import ConfigError, load_config  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="examples/subnet_a.toml")
    parser.add_argument("--out", default="reports/cross-coldkey")
    parser.add_argument("--duplicates", type=int, default=8)
    parser.add_argument("--rounds", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    scenario = run_cross_coldkey_scenario(
        config,
        duplicates=args.duplicates,
        rounds=args.rounds,
        seed=args.seed,
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "cross-coldkey.json"
    md_path = out / "cross-coldkey.md"
    json_path.write_text(
        json.dumps(scenario, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    md_path.write_text(render_markdown(scenario), encoding="utf-8")
    print(f"wrote {json_path}")
    print(f"wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())