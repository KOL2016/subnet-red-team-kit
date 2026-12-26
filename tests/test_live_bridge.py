from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from redteam.cli import main as redteam_main
from redteam.config import from_dict, load_config
from redteam.simulator import run_simulation
from redteam.snapshot import (
    SnapshotError,
    calibrate_config,
    load_snapshot,
    normalize_snapshot,
    summarize_snapshot,
)

ROOT = Path(__file__).resolve().parents[1]
EXPORTER_PATH = ROOT / "scripts" / "export_metagraph.py"


def _load_exporter_module():
    spec = importlib.util.spec_from_file_location("export_metagraph_under_test", EXPORTER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


exporter = _load_exporter_module()


class FakeUnitMismatchError(Exception):
    pass


class FakeBalance:
    """Mimics bittensor 11.x Balance: native .amount, guarded .alpha/.tao, no float()."""

    def __init__(self, amount: float, unit: str = "α", netuid: int = 1) -> None:
        self.amount = float(amount)
        self.unit = unit
        self.netuid = netuid
        self.rao = int(round(self.amount * 1_000_000_000))

    @property
    def alpha(self) -> float:
        if self.unit != "α":
            raise FakeUnitMismatchError("This balance is TAO (netuid 0), not alpha. Use .tao.")
        return self.amount

    @property
    def tao(self) -> float:
        if self.unit != "τ":
            raise FakeUnitMismatchError("This balance is alpha, not TAO. Use .alpha.")
        return self.amount

    def __float__(self) -> float:
        raise TypeError("float() argument must be a string or a real number, not 'Balance'")

    def __str__(self) -> str:
        prefix = "τ" if self.unit == "τ" else ""
        return f"{prefix}{self.amount}"


class LegacyBalance:
    """Older Balance-like object without .amount, only .alpha/.tao properties."""

    def __init__(self, amount: float, is_tao: bool) -> None:
        self._amount = float(amount)
        self._is_tao = is_tao

    @property
    def alpha(self) -> float:
        if self._is_tao:
            raise FakeUnitMismatchError("TAO balance has no alpha unit")
        return self._amount

    @property
    def tao(self) -> float:
        if not self._is_tao:
            raise FakeUnitMismatchError("alpha balance has no tao unit")
        return self._amount

    def __float__(self) -> float:
        raise TypeError("cannot float Balance")


def _neuron(uid: int, stake: float, permit: bool, *, tao: bool = False, emission: float = 0.0, incentive: float = 0.0):
    unit = "τ" if tao else "α"
    netuid = 0 if tao else 1
    return types.SimpleNamespace(
        uid=uid,
        total_stake=FakeBalance(stake, unit=unit, netuid=netuid),
        incentive=incentive,
        emission=FakeBalance(emission, unit="α", netuid=max(1, netuid)),
        dividends=0.01 if permit else 0.0,
        trust=0.0,
        rank=0.0,
        consensus=0.0,
        validator_trust=1.0 if permit else 0.0,
        validator_permit=permit,
        active=permit,
        last_update=12345,
    )


def _metagraph(netuid: int, neurons: list) -> types.SimpleNamespace:
    return types.SimpleNamespace(
        netuid=netuid,
        block=8729524,
        tempo=99,
        neurons=neurons,
    )


def _install_fake_bittensor(metagraph_obj=None, subtensor_error: Exception | None = None):
    class FakeSubnets:
        def metagraph(self, netuid: int):
            if subtensor_error is not None:
                raise subtensor_error
            return metagraph_obj

    class FakeSubtensor:
        def __init__(self, network: str) -> None:
            self.network = network
            self.subnets = FakeSubnets()

    fake_bt = types.SimpleNamespace(Subtensor=FakeSubtensor, __version__="11.3.17")
    return mock.patch.dict(sys.modules, {"bittensor": fake_bt})


class ExporterBridgeTests(unittest.TestCase):
    def test_root_netuid0_tao_balances_export_without_crash(self) -> None:
        neurons = [
            _neuron(0, 1741.403313568, True, tao=True, emission=0.0),
            _neuron(1, 250.0, False, tao=True, emission=0.0),
            _neuron(2, 90.5, True, tao=True, emission=0.0),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "root.json"
            with _install_fake_bittensor(_metagraph(0, neurons)), contextlib.redirect_stdout(io.StringIO()):
                rc = exporter.main(["--netuid", "0", "--network", "test", "--out", str(out)])
            self.assertEqual(rc, 0)
            raw = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(raw["stake_unit"], "tao")
            self.assertEqual([n["stake"] for n in raw["neurons"]], [1741.403313568, 250.0, 90.5])
            self.assertIn("emission", raw["neurons"][0])
            self.assertIn("11.3.17", raw["source"])

            normalized = load_snapshot(out)
            summary = summarize_snapshot(normalized)
            self.assertEqual(summary["stake_unit"], "tao")
            self.assertEqual(summary["miner_count"], 1)
            self.assertEqual(summary["validator_count"], 2)

    def test_alpha_subnet_export_preserves_fields(self) -> None:
        neurons = [
            _neuron(0, 105.13, True, emission=0.05, incentive=0.0),
            _neuron(1, 80.0, True, emission=0.03, incentive=0.0),
            _neuron(2, 20.0, True, emission=0.02, incentive=0.0),
            _neuron(3, 4.5, False, emission=0.004, incentive=0.0),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sn1.json"
            with _install_fake_bittensor(_metagraph(1, neurons)), contextlib.redirect_stdout(io.StringIO()):
                rc = exporter.main(["--netuid", "1", "--network", "test", "--out", str(out)])
            self.assertEqual(rc, 0)
            raw = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(raw["stake_unit"], "alpha")
            self.assertEqual(raw["neurons"][3]["stake"], 4.5)
            self.assertAlmostEqual(raw["neurons"][0]["emission"], 0.05)
            self.assertEqual(raw["neurons"][3]["validator_permit"], False)

    def test_legacy_balance_without_amount_uses_guarded_properties(self) -> None:
        self.assertEqual(exporter.balance_to_float(LegacyBalance(12.5, is_tao=False)), 12.5)
        self.assertEqual(exporter.balance_to_float(LegacyBalance(99.25, is_tao=True)), 99.25)
        self.assertEqual(exporter.balance_to_float(7.5), 7.5)

    def test_chain_failure_returns_1_without_uncaught_exception(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "never.json"
            stderr = io.StringIO()
            with (
                _install_fake_bittensor(subtensor_error=RuntimeError("endpoint timeout")),
                contextlib.redirect_stderr(stderr),
            ):
                rc = exporter.main(["--netuid", "8", "--network", "finney", "--out", str(out)])
            self.assertEqual(rc, 1)
            self.assertIn("error: failed to export metagraph", stderr.getvalue())
            self.assertIn("endpoint timeout", stderr.getvalue())
            self.assertFalse(out.exists())

    def test_missing_bittensor_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "none.json"
            stderr = io.StringIO()
            with mock.patch.dict(sys.modules, {"bittensor": None}), contextlib.redirect_stderr(stderr):
                rc = exporter.main(["--netuid", "8", "--out", str(out)])
            self.assertEqual(rc, 2)
            self.assertIn("bittensor is not installed", stderr.getvalue())

    def test_empty_neurons_returns_1_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "empty.json"
            stderr = io.StringIO()
            with (
                _install_fake_bittensor(_metagraph(99, [])),
                contextlib.redirect_stderr(stderr),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                rc = exporter.main(["--netuid", "99", "--network", "test", "--out", str(out)])
            self.assertEqual(rc, 1)
            self.assertIn("no neurons", stderr.getvalue())


def _testnet_style_snapshot() -> dict:
    return normalize_snapshot(
        {
            "schema": "subnet-red-team-kit/metagraph-v1",
            "netuid": 6,
            "block": 8729525,
            "network": "test",
            "tempo": 99,
            "source": "bittensor-sdk 11.3.17 / test",
            "neurons": [
                {"uid": 0, "stake": 3000.0, "incentive": 0.0, "emission": 0.12, "validator_permit": True},
                {"uid": 1, "stake": 2000.0, "incentive": 0.0, "emission": 0.06, "validator_permit": True},
                {"uid": 2, "stake": 1000.0, "incentive": 0.0, "emission": 0.04, "validator_permit": True},
                {"uid": 3, "stake": 0.0, "incentive": 0.0, "emission": 0.0, "validator_permit": False},
                {"uid": 4, "stake": 0.0, "incentive": 0.0, "emission": 0.0, "validator_permit": False},
                {"uid": 5, "stake": 0.0, "incentive": 0.0, "emission": 0.0, "validator_permit": False},
                {"uid": 6, "stake": 0.0, "incentive": 0.0, "emission": 0.0, "validator_permit": False},
            ],
        }
    )


class EmissionAndZeroStakeCalibrationTests(unittest.TestCase):
    def test_emission_gini_reveals_validator_emission_when_incentive_zero(self) -> None:
        summary = summarize_snapshot(_testnet_style_snapshot())
        self.assertEqual(summary["incentive_gini"], 0.0)
        self.assertEqual(summary["emission_nonzero_count"], 3)
        self.assertGreater(summary["emission_gini"], 0.4)
        self.assertEqual(summary["stake_unit"], "alpha")

    def test_parallel_arrays_emission_optional_and_non_intrusive(self) -> None:
        with_em = normalize_snapshot(
            {
                "uids": [0, 1],
                "stake": [10.0, 20.0],
                "incentive": [0.0, 0.0],
                "validator_permit": [True, False],
                "emission": [0.5, 0.0],
            }
        )
        self.assertEqual(with_em["neurons"][0]["emission"], 0.5)
        self.assertGreater(summarize_snapshot(with_em)["emission_gini"], 0.0)

        without_em = normalize_snapshot(
            {
                "uids": [0, 1],
                "stake": [10.0, 20.0],
                "incentive": [0.0, 0.0],
                "validator_permit": [True, False],
            }
        )
        self.assertNotIn("emission", without_em["neurons"][0])
        self.assertNotIn("emission", without_em)

    def test_default_calibrate_still_rejects_zero_stake_miners_with_diagnostics(self) -> None:
        with self.assertRaises(SnapshotError) as ctx:
            calibrate_config(_testnet_style_snapshot())
        msg = str(ctx.exception)
        self.assertTrue(msg.startswith("snapshot needs at least two nonzero-stake miners"))
        self.assertIn("registered_non_permit=4", msg)
        self.assertIn("zero_stake_non_permit=4", msg)
        self.assertIn("--include-zero-stake-miners", msg)

    def test_zero_stake_mode_assigns_floor_only_to_zero_stake_and_records_source(self) -> None:
        snap = _testnet_style_snapshot()
        snap["neurons"][3]["stake"] = 4.0  # one staked miner + three zero-stake miners
        cfg = calibrate_config(
            snap,
            rounds=15,
            seed=11,
            include_zero_stake_miners=True,
            zero_stake_floor=2.0,
        )
        self.assertEqual(cfg["num_miners"], 4)
        self.assertEqual(cfg["num_validators"], 3)
        self.assertEqual(sorted(cfg["miner_stakes"]), [2.0, 2.0, 2.0, 4.0])
        self.assertIn("include_zero_stake_miners=True", cfg["stake_source"])
        self.assertIn("zero_stake_miners=3", cfg["stake_source"])

        # Exported on-chain stake values remain untouched.
        self.assertEqual(snap["neurons"][4]["stake"], 0.0)

        parsed = from_dict(cfg)
        result = run_simulation(parsed, rounds=15, seed=11)
        self.assertTrue(result.summary["attacker_reward_share"]["mean"] >= 0.0)

    def test_single_validator_snapshot_is_modelable_and_zero_validators_rejected(self) -> None:
        one_validator = normalize_snapshot(
            {
                "netuid": 98,
                "neurons": [
                    {"uid": 0, "stake": 100.0, "incentive": 0.0, "validator_permit": True},
                    {"uid": 1, "stake": 0.0, "incentive": 0.0, "validator_permit": False},
                    {"uid": 2, "stake": 0.0, "incentive": 0.0, "validator_permit": False},
                    {"uid": 3, "stake": 0.0, "incentive": 0.0, "validator_permit": False},
                ],
            }
        )
        cfg = calibrate_config(one_validator, include_zero_stake_miners=True)
        self.assertEqual(cfg["num_validators"], 1)
        parsed = from_dict(cfg)
        result = run_simulation(parsed, rounds=3, seed=1)
        self.assertEqual(result.summary["validator_count"], 1)

        snap = normalize_snapshot(
            {
                "netuid": 99,
                "neurons": [
                    {"uid": 0, "stake": 100.0, "incentive": 0.0, "validator_permit": True},
                    {"uid": 1, "stake": 100.0, "incentive": 0.0, "validator_permit": True},
                    {"uid": 2, "stake": 0.0, "incentive": 0.0, "validator_permit": False},
                    {"uid": 3, "stake": 0.0, "incentive": 0.0, "validator_permit": False},
                    {"uid": 4, "stake": 0.0, "incentive": 0.0, "validator_permit": False},
                ],
            }
        )
        snap["neurons"] = [n for n in snap["neurons"] if not n["validator_permit"]]
        with self.assertRaises(SnapshotError) as ctx:
            calibrate_config(snap, include_zero_stake_miners=True)
        self.assertTrue(
            str(ctx.exception).startswith("snapshot needs at least one nonzero-stake validator")
        )

    def test_invalid_zero_stake_floor_rejected_only_when_enabled(self) -> None:
        snap = _testnet_style_snapshot()
        for bad in (0, -1.0, float("nan")):
            with self.assertRaises(SnapshotError):
                calibrate_config(snap, include_zero_stake_miners=True, zero_stake_floor=bad)
        # When flag is False the default behavior is untouched (still fails for 0 miners).
        with self.assertRaises(SnapshotError):
            calibrate_config(snap, include_zero_stake_miners=False, zero_stake_floor=0)

    def test_cli_calibrate_flags_end_to_end(self) -> None:
        snap = _testnet_style_snapshot()
        with tempfile.TemporaryDirectory() as tmp:
            snap_path = Path(tmp) / "snap.json"
            out_path = Path(tmp) / "cfg.json"
            snap_path.write_text(json.dumps(snap), encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc_default = redteam_main(
                    ["calibrate", "--snapshot", str(snap_path), "--out", str(out_path), "--rounds", "5"]
                )
                rc_opt_in = redteam_main(
                    [
                        "calibrate",
                        "--snapshot",
                        str(snap_path),
                        "--out",
                        str(out_path),
                        "--rounds",
                        "5",
                        "--include-zero-stake-miners",
                        "--zero-stake-floor",
                        "1.5",
                    ]
                )
            self.assertEqual(rc_default, 2)
            self.assertEqual(rc_opt_in, 0)
            cfg = load_config(out_path)
            self.assertEqual(cfg.num_miners, 4)
            self.assertEqual(tuple(cfg.miner_stakes), (1.5, 1.5, 1.5, 1.5))


if __name__ == "__main__":
    unittest.main()
