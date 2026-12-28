"""Core data models for the simulator."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Miner:
    uid: int
    role: str
    quality: float
    stake: float
    strength: float = 0.0
    group: int | None = None
    detected: bool = False
    final_reward: float = 0.0
    detectability: float | None = None
    quality_multiplier: float | None = None
    # v0.5.0: identity, submission fingerprint, and multi-round state machine.
    coldkey: str | None = None
    submission: str | None = None
    active: bool = True
    entry_round: int = 0
    exit_round: int | None = None
    pause_after_detection: int = 0
    paused_until: int = 0

    @property
    def is_attacker(self) -> bool:
        return self.role != "honest"

    def to_dict(self) -> dict[str, Any]:
        return {
            "uid": self.uid,
            "role": self.role,
            "quality": round(self.quality, 6),
            "stake": round(self.stake, 6),
            "group": self.group,
            "detected": self.detected,
            "final_reward": round(self.final_reward, 6),
            "detectability": (
                round(self.detectability, 6) if self.detectability is not None else None
            ),
            "quality_multiplier": (
                round(self.quality_multiplier, 6)
                if self.quality_multiplier is not None
                else None
            ),
            "coldkey": self.coldkey,
            "submission": self.submission,
            "active": self.active,
            "entry_round": self.entry_round,
            "exit_round": self.exit_round,
            "pause_after_detection": self.pause_after_detection,
        }


@dataclass
class Validator:
    uid: int
    role: str
    stake: float
    group: int | None = None
    copied_from: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "uid": self.uid,
            "role": self.role,
            "stake": round(self.stake, 6),
            "group": self.group,
            "copied_from": self.copied_from,
        }


@dataclass
class RoundMetrics:
    round: int
    attacker_reward_share: float
    honest_reward_share: float
    attacker_uid_share: float
    capture_ratio: float
    gini: float
    consensus_deviation: float
    detection_rate: float
    false_positive_rate: float
    attack_roi: float
    total_detected: int
    nobody_paid: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "round": self.round,
            "attacker_reward_share": round(self.attacker_reward_share, 6),
            "honest_reward_share": round(self.honest_reward_share, 6),
            "attacker_uid_share": round(self.attacker_uid_share, 6),
            "capture_ratio": round(self.capture_ratio, 6),
            "gini": round(self.gini, 6),
            "consensus_deviation": round(self.consensus_deviation, 6),
            "detection_rate": round(self.detection_rate, 6),
            "false_positive_rate": round(self.false_positive_rate, 6),
            "attack_roi": round(self.attack_roi, 6),
            "total_detected": self.total_detected,
            "nobody_paid": self.nobody_paid,
        }


@dataclass
class SimulationResult:
    config: dict[str, Any]
    summary: dict[str, Any]
    rounds: list[RoundMetrics] = field(default_factory=list)
    per_attack: dict[str, dict[str, float]] = field(default_factory=dict)
    miners: list[dict[str, Any]] = field(default_factory=list)
    validators: list[dict[str, Any]] = field(default_factory=list)
    seed_summaries: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = {
            "config": self.config,
            "summary": self.summary,
            "rounds": [r.to_dict() for r in self.rounds],
            "per_attack": self.per_attack,
            "miners": self.miners,
            "validators": self.validators,
        }
        if self.seed_summaries:
            data["seed_summaries"] = self.seed_summaries
        return data
