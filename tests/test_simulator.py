from __future__ import annotations

import io
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from statistics import mean

from redteam.attacks import build_miners
from redteam.cli import main
from redteam.config import DEFAULT_TOML, AttackSpec, SubnetConfig, load_config
from redteam.gate import evaluate_result, thresholds_from_preset
from redteam.models import Miner
from redteam.report import write_html
from redteam.scoring import compute_rewards, compute_round_metrics, update_detection
from redteam.simulator import run_simulation


class SimulatorTests(unittest.TestCase):
    def setUp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "subnet.toml"
            path.write_text(DEFAULT_TOML, encoding="utf-8")
            self.config = load_config(path)

    def test_deterministic_for_same_seed(self) -> None:
        first = run_simulation(self.config, rounds=12, seed=self.config.seed).to_dict()
        second = run_simulation(self.config, rounds=12, seed=self.config.seed).to_dict()
        self.assertEqual(first, second)

    def test_attackers_and_honest_miners_are_present(self) -> None:
        result = run_simulation(self.config, rounds=12)
        summary = result.summary
        self.assertEqual(summary["attacker_count"], 26)
        self.assertGreater(summary["honest_count"], 0)
        self.assertEqual(len(result.rounds), 12)

    def test_metrics_are_bounded(self) -> None:
        result = run_simulation(self.config, rounds=12)
        for row in result.rounds:
            self.assertGreaterEqual(row.attacker_reward_share, 0.0)
            self.assertLessEqual(row.attacker_reward_share, 1.0)
            self.assertGreaterEqual(row.gini, 0.0)
            self.assertLessEqual(row.gini, 1.0)
            self.assertGreaterEqual(row.detection_rate, 0.0)
            self.assertLessEqual(row.detection_rate, 1.0)

    def test_final_rewards_sum_to_one(self) -> None:
        result = run_simulation(self.config, rounds=12)
        self.assertAlmostEqual(
            sum(miner["final_reward"] for miner in result.miners),
            1.0,
            places=5,
        )
        self.assertTrue(any(miner["role"] != "honest" for miner in result.miners))

    def test_html_report_is_self_contained(self) -> None:
        result = run_simulation(self.config, rounds=8)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.html"
            write_html(result.to_dict(), path)
            text = path.read_text(encoding="utf-8")
        self.assertIn("<!doctype html>", text)
        self.assertIn("demo-subnet-a", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_html_report_renders_gate_and_top_leaks(self) -> None:
        result = run_simulation(self.config, rounds=12)
        data = result.to_dict()
        data["gate"] = evaluate_result(
            data,
            thresholds_from_preset("balanced"),
            preset="balanced",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.html"
            write_html(data, path)
            text = path.read_text(encoding="utf-8")
        self.assertIn("CI gate", text)
        self.assertIn("Top leaking UIDs", text)
        self.assertIn("Top attacker UID", text)
        self.assertIn("Reward / stake", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_cli_run_writes_both_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code = main(
                [
                    "run",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--rounds",
                    "6",
                    "--quiet",
                ]
            )
            self.assertEqual(code, 0)
            self.assertTrue((out_dir / "result.json").exists())
            self.assertTrue((out_dir / "report.html").exists())

    def test_cli_run_attaches_gate_to_both_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code = main(
                [
                    "run",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--rounds",
                    "6",
                    "--quiet",
                    "--gate-preset",
                    "permissive",
                ]
            )
            self.assertEqual(code, 0)
            data = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(data["gate"]["preset"], "permissive")
            self.assertIn("passed", data["gate"])
            self.assertEqual(len(data["gate"]["checks"]), 4)
            report = (out_dir / "report.html").read_text(encoding="utf-8")
            self.assertIn("CI gate", report)
            self.assertIn("preset permissive", report)

    def test_cli_fail_on_gate_returns_one_after_writing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code = main(
                [
                    "run",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--rounds",
                    "30",
                    "--quiet",
                    "--gate-preset",
                    "balanced",
                    "--fail-on-gate",
                ]
            )
            self.assertEqual(code, 1)
            self.assertTrue((out_dir / "result.json").exists())
            self.assertTrue((out_dir / "report.html").exists())


    def test_real_stake_profile_is_used_and_normalized(self) -> None:
        config = SubnetConfig(
            name="real-profile",
            num_miners=6,
            num_validators=3,
            miner_stakes=(1.0, 2.0, 3.0, 4.0, 5.0, 6.0),
            validator_stakes=(1.0, 2.0, 3.0),
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        result = run_simulation(config, rounds=5, seed=1)
        self.assertEqual(len(result.miners), 6)
        self.assertEqual(len(result.validators), 3)
        self.assertAlmostEqual(sum(m["stake"] for m in result.miners), 1.0, places=5)
        self.assertAlmostEqual(sum(v["stake"] for v in result.validators), 1.0, places=5)

    def test_top_attacker_assignment_gives_largest_validator_stake_to_attacker(self) -> None:
        config = SubnetConfig(
            name="stake-capture",
            num_miners=6,
            num_validators=4,
            colluder_validator_fraction=0.25,
            weight_copier_fraction=0.25,
            validator_stakes=(1.0, 2.0, 3.0, 100.0),
            stake_assignment="top_attackers",
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        result = run_simulation(config, rounds=3, seed=1)
        largest = max(result.validators, key=lambda v: v["stake"])
        self.assertNotEqual(largest["role"], "honest")

    def test_miner_stake_changes_simulation_rewards(self) -> None:
        skewed = SubnetConfig(
            name="skewed-miner-stake",
            num_miners=6,
            num_validators=3,
            miner_stake_weight=1.0,
            miner_stakes=(1.0, 2.0, 3.0, 4.0, 5.0, 6.0),
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        equal = SubnetConfig(
            name="equal-miner-stake",
            num_miners=6,
            num_validators=3,
            miner_stake_weight=1.0,
            miner_stakes=(1.0,) * 6,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        skewed_run = run_simulation(skewed, rounds=6, seed=1)
        equal_run = run_simulation(equal, rounds=6, seed=1)
        self.assertNotAlmostEqual(
            skewed_run.summary["attacker_reward_share"]["mean"],
            equal_run.summary["attacker_reward_share"]["mean"],
            places=6,
        )
        self.assertEqual(skewed.miner_stake_weight, 1.0)

    def test_default_miner_stake_weight_is_stake_neutral(self) -> None:
        self.assertEqual(self.config.miner_stake_weight, 0.0)
        self.assertEqual(SubnetConfig().miner_stake_weight, 0.0)

        skewed = SubnetConfig(
            name="default-skewed",
            num_miners=6,
            num_validators=3,
            miner_stakes=(1.0, 2.0, 3.0, 4.0, 5.0, 6.0),
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        equal = SubnetConfig(
            name="default-equal",
            num_miners=6,
            num_validators=3,
            miner_stakes=(1.0,) * 6,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        skewed_run = run_simulation(skewed, rounds=6, seed=1)
        equal_run = run_simulation(equal, rounds=6, seed=1)
        self.assertEqual(
            skewed_run.summary["attacker_reward_share"]["mean"],
            equal_run.summary["attacker_reward_share"]["mean"],
        )

    def test_miner_stake_weight_zero_ignores_miner_stakes(self) -> None:
        config_a = SubnetConfig(
            name="no-overlay",
            num_miners=4,
            num_validators=3,
            miner_stake_weight=0.0,
            miner_stakes=(1.0, 2.0, 3.0, 4.0),
        )
        config_b = SubnetConfig(
            name="no-overlay",
            num_miners=4,
            num_validators=3,
            miner_stake_weight=0.0,
            miner_stakes=(1.0, 1.0, 1.0, 1.0),
        )
        miners_a = [
            Miner(uid=0, role="honest", quality=0.5, stake=1.0),
            Miner(uid=1, role="honest", quality=0.5, stake=2.0),
            Miner(uid=2, role="lazy", quality=0.5, stake=3.0, detectability=0.55),
            Miner(uid=3, role="honest", quality=0.5, stake=4.0),
        ]
        miners_b = [Miner(**{**m.__dict__, "stake": 1.0}) for m in miners_a]
        gross_a, _ = compute_rewards([0.25] * 4, miners_a, config_a)
        gross_b, _ = compute_rewards([0.25] * 4, miners_b, config_b)
        self.assertEqual(gross_a, gross_b)

    def test_roi_supports_negative_values_and_one_time_cost(self) -> None:
        config = SubnetConfig(
            name="roi",
            num_miners=2,
            num_validators=3,
            registration_cost=0.1,
            miner_stake_weight=0.0,
            rounds=10,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        miners = [
            Miner(uid=0, role="honest", quality=0.5, stake=0.5),
            Miner(uid=1, role="lazy", quality=0.5, stake=0.5, detectability=0.55),
        ]
        gross_zero, roi_zero = compute_rewards(
            [1.0, 0.0], miners, config, horizon_rounds=10
        )
        self.assertEqual(gross_zero[1], 0.0)
        self.assertAlmostEqual(roi_zero, -1.0, places=9)

        gross_small, roi_small = compute_rewards(
            [0.9999, 0.0001], miners, config, horizon_rounds=10
        )
        self.assertGreater(gross_small[1], 0.0)
        self.assertLess(roi_small, 0.0)

        # 10 rounds: the whole horizon reward pool is 1.0 against one-time cost
        # 0.1, so ROI = (1.0 - 0.1) / 0.1 = 9.0 on every round.
        _, roi_paid = compute_rewards([0.0, 1.0], miners, config, horizon_rounds=10)
        self.assertAlmostEqual(roi_paid, 9.0, places=9)
        per_round_rois = [
            compute_rewards([0.0, 1.0], miners, config, horizon_rounds=10)[1]
            for _ in range(10)
        ]
        self.assertAlmostEqual(mean(per_round_rois), 9.0, places=9)

    def test_all_zero_consensus_reports_nobody_paid(self) -> None:
        config = SubnetConfig(
            name="zero-payout",
            num_miners=2,
            num_validators=3,
            registration_cost=0.01,
            miner_stake_weight=0.0,
            rounds=5,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        miners = [
            Miner(uid=0, role="honest", quality=0.5, stake=0.5),
            Miner(uid=1, role="lazy", quality=0.5, stake=0.5, detectability=0.55),
        ]
        gross, roi = compute_rewards([0.0, 0.0], miners, config, horizon_rounds=5)
        self.assertEqual(gross, [0.0, 0.0])
        self.assertAlmostEqual(roi, -1.0, places=9)
        metrics = compute_round_metrics(
            0, miners, [0.0, 0.0], gross, 0.0, roi
        )
        self.assertTrue(metrics.nobody_paid)
        self.assertEqual(metrics.attacker_reward_share, 0.0)
        self.assertEqual(metrics.honest_reward_share, 0.0)

    def test_per_attack_overrides_quality_and_detectability(self) -> None:
        base = SubnetConfig(
            name="override-base",
            num_miners=6,
            num_validators=3,
            immunity_rounds=0,
            detector_sensitivity=1.0,
            rounds=4,
            attacks=(AttackSpec("lazy", 1, 1.0),),
        )
        overridden = SubnetConfig(
            name="override-measured",
            num_miners=6,
            num_validators=3,
            immunity_rounds=0,
            detector_sensitivity=1.0,
            rounds=4,
            attacks=(
                AttackSpec(
                    "lazy",
                    1,
                    1.0,
                    quality_multiplier=1.0,
                    detectability=1.0,
                ),
            ),
        )
        base_miners = build_miners(base, random.Random(3))
        over_miners = build_miners(overridden, random.Random(3))
        base_lazy = next(m for m in base_miners if m.role == "lazy")
        over_lazy = next(m for m in over_miners if m.role == "lazy")
        self.assertGreater(over_lazy.quality, base_lazy.quality)
        self.assertEqual(over_lazy.detectability, 1.0)
        result = run_simulation(overridden, rounds=4, seed=3)
        self.assertEqual(result.per_attack["lazy"]["mean_detection_rate"], 1.0)
        self.assertEqual(result.per_attack["lazy"]["final_detection_rate"], 1.0)

    def test_multi_seed_reports_cross_seed_ci_and_is_deterministic(self) -> None:
        first = run_simulation(self.config, rounds=8, seed=42, seeds=4)
        second = run_simulation(self.config, rounds=8, seed=42, seeds=4)
        self.assertEqual(first.to_dict(), second.to_dict())
        summary = first.summary
        self.assertEqual(summary["seed_count"], 4)
        self.assertEqual(summary["seeds"], [42, 43, 44, 45])
        self.assertEqual(summary["ci_scope"], "cross-seed")
        self.assertIn("cross-seed", summary["ci_method"])
        block = summary["attacker_reward_share"]
        self.assertLessEqual(block["ci95_low"], block["mean"] + 1e-9)
        self.assertGreaterEqual(block["ci95_high"], block["mean"] - 1e-9)
        self.assertLessEqual(block["seed_min"], block["seed_max"])
        self.assertEqual(len(first.seed_summaries), 4)

    def test_single_seed_labels_round_to_round_ci(self) -> None:
        result = run_simulation(self.config, rounds=8, seed=42)
        self.assertEqual(result.summary["ci_scope"], "round-to-round")
        self.assertIn("round-to-round", result.summary["ci_method"])
        self.assertEqual(result.summary["seed_count"], 1)

    def test_cli_seeds_writes_cross_seed_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code = main(
                [
                    "run",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--rounds",
                    "4",
                    "--seeds",
                    "3",
                    "--quiet",
                ]
            )
            self.assertEqual(code, 0)
            data = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(data["summary"]["seed_count"], 3)
            self.assertEqual(data["summary"]["ci_scope"], "cross-seed")
            self.assertEqual(len(data["seed_summaries"]), 3)

    def test_consensus_mode_mean_changes_simulation(self) -> None:
        weighted = replace(self.config, consensus="weighted_median")
        mean_mode = replace(self.config, consensus="mean")
        weighted_result = run_simulation(weighted, rounds=30, seed=7).to_dict()
        mean_result = run_simulation(mean_mode, rounds=30, seed=7).to_dict()
        self.assertEqual(mean_result["config"]["consensus"], "mean")
        self.assertNotEqual(
            weighted_result["summary"]["attacker_reward_share"],
            mean_result["summary"]["attacker_reward_share"],
        )

    def test_cli_seed_and_rounds_override_are_saved_in_json_and_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            code = main(
                [
                    "run",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--seed",
                    "7",
                    "--rounds",
                    "50",
                    "--quiet",
                ]
            )
            self.assertEqual(code, 0)
            data = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(data["config"]["seed"], 7)
            self.assertEqual(data["config"]["rounds"], 50)
            self.assertEqual(data["summary"]["rounds"], 50)
            self.assertEqual(data["summary"]["seed"], 7)
            self.assertEqual(len(data["rounds"]), 50)
            report = (out_dir / "report.html").read_text(encoding="utf-8")
            self.assertIn("Seed 7 · 50 rounds", report)
            self.assertIn("consensus weighted_median", report)

    def test_per_attack_reward_share_is_all_round_mean(self) -> None:
        result = run_simulation(self.config, rounds=12, seed=42)
        role_sum = sum(
            stats["mean_reward_share_of_subnet"]
            for stats in result.per_attack.values()
        )
        self.assertAlmostEqual(
            role_sum, result.summary["attacker_reward_share"]["mean"], places=6
        )
        final_sum = sum(
            stats["final_reward_share_of_subnet"]
            for stats in result.per_attack.values()
        )
        self.assertNotAlmostEqual(final_sum, role_sum, places=4)
        attacker_share_sum = sum(
            stats["mean_reward_share_of_attackers"]
            for stats in result.per_attack.values()
        )
        self.assertAlmostEqual(attacker_share_sum, 1.0, places=6)

    def test_multi_seed_per_attack_means_all_seeds(self) -> None:
        result = run_simulation(self.config, rounds=6, seed=42, seeds=3)
        singles = [
            run_simulation(self.config, rounds=6, seed=seed)
            for seed in (42, 43, 44)
        ]
        for role, stats in result.per_attack.items():
            expected = mean(
                single.per_attack[role]["mean_reward_share_of_subnet"]
                for single in singles
            )
            self.assertAlmostEqual(
                stats["mean_reward_share_of_subnet"], expected, places=6
            )
            self.assertEqual(stats["seed_count"], 3)
        self.assertNotAlmostEqual(
            result.per_attack["lazy"]["mean_reward_share_of_subnet"],
            singles[0].per_attack["lazy"]["mean_reward_share_of_subnet"],
            places=6,
        )

    def test_cli_per_attack_label_reports_seed_scope_and_mean_reward(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "subnet.toml"
            config_path.write_text(DEFAULT_TOML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main(
                    [
                        "run",
                        "--config",
                        str(config_path),
                        "--out",
                        str(out_dir),
                        "--rounds",
                        "4",
                        "--seeds",
                        "3",
                    ]
                )
            self.assertEqual(code, 0)
            output = buffer.getvalue()
            self.assertIn("mean over 3 seeds", output)
            self.assertIn("reward_share=", output)

    def test_winner_take_all_pays_top_uid_only_and_ties_to_lower_uid(self) -> None:
        config = SubnetConfig(
            name="wta",
            num_miners=3,
            num_validators=1,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            registration_cost=0.01,
            payout="winner_take_all",
            winner_margin=0.0,
            rounds=10,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        miners = [
            Miner(uid=0, role="honest", quality=0.5, stake=0.5),
            Miner(uid=1, role="lazy", quality=0.5, stake=0.25, detectability=0.5),
            Miner(uid=2, role="honest", quality=0.5, stake=0.25),
        ]
        gross, _ = compute_rewards([0.2, 0.5, 0.3], miners, config, horizon_rounds=10)
        self.assertEqual(gross, [0.0, 1.0, 0.0])
        tied, _ = compute_rewards([0.4, 0.4, 0.2], miners, config, horizon_rounds=10)
        self.assertEqual(tied, [1.0, 0.0, 0.0])

    def test_winner_take_all_burns_round_when_margin_is_not_met(self) -> None:
        config = SubnetConfig(
            name="wta-margin",
            num_miners=3,
            num_validators=1,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            registration_cost=0.01,
            payout="winner_take_all",
            winner_margin=0.10,
            rounds=10,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        miners = [
            Miner(uid=0, role="honest", quality=0.5, stake=0.5),
            Miner(uid=1, role="lazy", quality=0.5, stake=0.25, detectability=0.5),
            Miner(uid=2, role="honest", quality=0.5, stake=0.25),
        ]
        burned, roi = compute_rewards(
            [0.40, 0.37, 0.23], miners, config, horizon_rounds=10
        )
        self.assertEqual(burned, [0.0, 0.0, 0.0])
        self.assertAlmostEqual(roi, -1.0, places=9)
        paid, _ = compute_rewards(
            [0.50, 0.40, 0.10], miners, config, horizon_rounds=10
        )
        self.assertEqual(paid, [1.0, 0.0, 0.0])

    def test_honest_false_positive_rate_is_independent_of_detector_sensitivity(self) -> None:
        miners = [Miner(uid=0, role="honest", quality=0.5, stake=1.0)]
        always = SubnetConfig(
            num_miners=2,
            num_validators=1,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            immunity_rounds=0,
            detector_sensitivity=0.01,
            honest_false_positive_rate=1.0,
        )
        update_detection(miners, always, random.Random(1), 0)
        self.assertTrue(miners[0].detected)
        never = replace(always, detector_sensitivity=1.0, honest_false_positive_rate=0.0)
        miners[0].detected = False
        update_detection(miners, never, random.Random(1), 0)
        self.assertFalse(miners[0].detected)

    def test_single_validator_subnet_runs(self) -> None:
        config = SubnetConfig(
            name="single-validator",
            num_miners=3,
            num_validators=1,
            colluder_validator_fraction=0.0,
            weight_copier_fraction=0.0,
            attacks=(AttackSpec("lazy", 1, 0.5),),
        )
        result = run_simulation(config, rounds=3, seed=1)
        self.assertEqual(result.summary["validator_count"], 1)

    def test_zero_attacker_subnet_passes_all_gate_presets(self) -> None:
        config = SubnetConfig(
            name="clean-subnet",
            num_miners=8,
            num_validators=3,
            attacks=(),
        )
        result = run_simulation(config, rounds=5, seed=3)
        data = result.to_dict()
        self.assertEqual(data["summary"]["attacker_count"], 0)
        for preset in ("permissive", "balanced", "strict"):
            gate = evaluate_result(data, thresholds_from_preset(preset), preset=preset)
            self.assertTrue(gate["passed"], preset)
            self.assertEqual(gate["failed"], 0)
            detection = next(
                check for check in gate["checks"] if check["metric"] == "detection_rate"
            )
            self.assertTrue(detection["skipped"])
            self.assertTrue(detection["passed"])
        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "report.html"
            data["gate"] = evaluate_result(
                data, thresholds_from_preset("balanced"), preset="balanced"
            )
            write_html(data, report_path)
            report = report_path.read_text(encoding="utf-8")
            self.assertIn("SKIP", report)
            self.assertIn("skipped as not applicable", report)


if __name__ == "__main__":
    unittest.main()
