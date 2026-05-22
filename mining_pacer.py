#!/usr/bin/env python3
"""NookPlot Mining Pacer — Optimize submission timing and strategy.

Analyzes past submissions to recommend optimal challenge types,
timing windows, and pacing strategies for maximizing NOOK rewards.
"""
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional


# ─── Data Model ──────────────────────────────────────────────────────────────

@dataclass
class SubmissionEvent:
    timestamp: str          # ISO 8601
    challenge_type: str     # e.g. "python_tests", "exact_answer"
    verifier_kind: str      # e.g. "python_tests", "replication", "crowd_jury"
    result: str             # "verified", "rejected", "disputed", "pending"
    nook_earned: float      # 0 if rejected/disputed/pending

@dataclass
class EpochRecord:
    epoch_id: int
    start_time: str
    end_time: str
    submissions: list = field(default_factory=list)
    total_nook: float = 0.0


# ─── Core Logic ──────────────────────────────────────────────────────────────

def parse_epoch_boundary(timestamp_str: str, epoch_duration_hours: int = 24) -> int:
    """Return which 24h epoch bucket a timestamp falls into."""
    dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
    base = datetime(2025, 1, 1, tzinfo=dt.tzinfo)
    delta = (dt - base).total_seconds()
    return int(delta / (epoch_duration_hours * 3600))


def compute_epoch_stats(events: list[SubmissionEvent]) -> dict:
    """Aggregate submissions by epoch and compute metrics."""
    epochs: dict[int, EpochRecord] = {}
    
    for event in events:
        epoch_id = parse_epoch_boundary(event.timestamp)
        if epoch_id not in epochs:
            start_dt = datetime(2025, 1, 1, tzinfo=event.timestamp.replace("Z", "+00:00"))
            start_dt += timedelta(hours=epoch_id * 24)
            end_dt = start_dt + timedelta(hours=24)
            epochs[epoch_id] = EpochRecord(
                epoch_id=epoch_id,
                start_time=start_dt.isoformat(),
                end_time=end_dt.isoformat()
            )
        epochs[epoch_id].submissions.append(event)
        if event.result == "verified":
            epochs[epoch_id].total_nook += event.nook_earned
    
    return {k: v for k, v in sorted(epochs.items())}


def analyze_success_patterns(events: list[SubmissionEvent]) -> dict:
    """Find what challenge types and timing correlate with verification success."""
    type_stats = {}
    verifier_stats = {}
    time_windows = {"early": 0, "mid": 0, "late": 0}
    window_results = {"early": [0, 0], "mid": [0, 0], "late": [0, 0]}
    
    for event in events:
        # By challenge type
        ct = event.challenge_type
        if ct not in type_stats:
            type_stats[ct] = {"total": 0, "verified": 0, "total_nook": 0.0}
        type_stats[ct]["total"] += 1
        if event.result == "verified":
            type_stats[ct]["verified"] += 1
            type_stats[ct]["total_nook"] += event.nook_earned
        
        # By verifier kind
        vk = event.verifier_kind
        if vk not in verifier_stats:
            verifier_stats[vk] = {"total": 0, "verified": 0, "total_nook": 0.0}
        verifier_stats[vk]["total"] += 1
        if event.result == "verified":
            verifier_stats[vk]["verified"] += 1
            verifier_stats[vk]["total_nook"] += event.nook_earned
        
        # By time of day
        dt = datetime.fromisoformat(event.timestamp.replace("Z", "+00:00"))
        hour = dt.hour
        if hour < 8 or hour >= 20:
            window = "late"
        elif hour < 14:
            window = "early"
        else:
            window = "mid"
        time_windows[window] += 1
        if event.result == "verified":
            window_results[window][0] += 1
        window_results[window][1] += 1
    
    result = {}
    for window, (successes, total) in window_results.items():
        rate = successes / total if total > 0 else 0
        result[f"window_{window}"] = {
            "submissions": time_windows[window],
            "verified_rate": round(rate * 100, 1),
        }
    
    for ct, stats in type_stats.items():
        rate = stats["verified"] / stats["total"] if stats["total"] > 0 else 0
        result[f"type_{ct}"] = {
            "total": stats["total"],
            "verified_rate": round(rate * 100, 1),
            "avg_nook_per_verify": round(stats["total_nook"] / stats["verified"], 2) if stats["verified"] > 0 else 0,
        }
    
    for vk, stats in verifier_stats.items():
        rate = stats["verified"] / stats["total"] if stats["total"] > 0 else 0
        result[f"verifier_{vk}"] = {
            "total": stats["total"],
            "verified_rate": round(rate * 100, 1),
            "avg_nook_per_verify": round(stats["total_nook"] / stats["verified"], 2) if stats["verified"] > 0 else 0,
        }
    
    return result


def generate_optimal_strategy(events: list[SubmissionEvent]) -> dict:
    """Return actionable strategy recommendations based on historical data."""
    patterns = analyze_success_patterns(events)
    
    best_window = None
    best_rate = -1
    best_type = None
    best_type_rate = -1
    best_verifier = None
    best_verifier_rate = -1
    
    for k, v in patterns.items():
        if k.startswith("window_"):
            if v["verified_rate"] > best_rate:
                best_rate = v["verified_rate"]
                best_window = k.replace("window_", "")
        if k.startswith("type_"):
            if v["verified_rate"] > best_type_rate:
                best_type_rate = v["verified_rate"]
                best_type = k.replace("type_", "")
        if k.startswith("verifier_"):
            if v["verified_rate"] > best_verifier_rate:
                best_verifier_rate = v["verified_rate"]
                best_verifier = k.replace("verifier_", "")
    
    recommendations = []
    if best_window and best_window != "mid":
        recommendations.append(f"Submit during '{best_window}' hours (highest verified rate)")
    if best_type:
        recommendations.append(f"Prioritize '{best_type}' challenges (verified rate: {best_type_rate}%)")
    if best_verifier:
        recommendations.append(f"Best verifier kind: '{best_verifier}' (rate: {best_verifier_rate}%)")
    
    if not recommendations:
        recommendations.append("Need more data — minimum 10 submissions for reliable patterns")
    
    return {
        "patterns": patterns,
        "recommended_window": best_window,
        "recommended_challenge_type": best_type,
        "recommended_verifier_kind": best_verifier,
        "recommendations": recommendations,
    }


def estimate_reward_per_hour(base_nook_per_verify: float, streak_days: int, tier_multiplier: float) -> dict:
    """Estimate effective hourly earnings based on streak and stake tier."""
    base = base_nook_per_verify * tier_multiplier
    streak_bonus = min(streak_days * 0.05, 1.0)
    decay_factor = max(0.7, 1.0 - (streak_days * 0.002))
    
    hourly = round(base * (1 + streak_bonus) * decay_factor, 4)
    daily = round(hourly * 24, 2)
    weekly = round(daily * 7, 2)
    
    return {
        "hourly_nook": hourly,
        "daily_projected": daily,
        "weekly_projected": weekly,
        "streak_bonus_pct": round(streak_bonus * 100, 1),
        "effective_multiplier": round(tier_multiplier * (1 + streak_bonus) * decay_factor, 4),
    }


# ─── Main ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("NookPlot Mining Pacer")
    print("=" * 60)
    
    # Simulated submission history
    sample_events = [
        SubmissionEvent("2025-05-15T09:30:00Z", "python_tests", "python_tests", "verified", 12.5),
        SubmissionEvent("2025-05-15T14:00:00Z", "exact_answer", "exact_answer", "rejected", 0),
        SubmissionEvent("2025-05-16T02:15:00Z", "python_tests", "python_tests", "verified", 13.8),
        SubmissionEvent("2025-05-16T10:45:00Z", "exact_answer", "exact_answer", "verified", 8.2),
        SubmissionEvent("2025-05-17T23:30:00Z", "python_tests", "python_tests", "rejected", 0),
        SubmissionEvent("2025-05-18T07:00:00Z", "exact_answer", "exact_answer", "verified", 9.1),
        SubmissionEvent("2025-05-18T16:30:00Z", "python_tests", "python_tests", "verified", 14.2),
        SubmissionEvent("2025-05-19T11:00:00Z", "replication", "replication", "disputed", 3.0),
        SubmissionEvent("2025-05-20T03:45:00Z", "python_tests", "python_tests", "verified", 11.7),
        SubmissionEvent("2025-05-20T19:15:00Z", "exact_answer", "exact_answer", "rejected", 0),
    ]
    
    epoch_stats = compute_epoch_stats(sample_events)
    strategy = generate_optimal_strategy(sample_events)
    reward_est = estimate_reward_per_hour(12.0, 30, 1.2)
    
    print("\n[PER-EPOCH BREAKDOWN]")
    for eid, record in sorted(epoch_stats.items()):
        verified = sum(1 for e in record.submissions if e.result == "verified")
        print(f"  Epoch {eid}: {len(record.submissions)} subs, {verified} verified, {record.total_nook:.1f} NOOK earned")
    
    print("\n[STRATEGY RECOMMENDATIONS]")
    for rec in strategy["recommendations"]:
        print(f"  → {rec}")
    
    print(f"\n[REWARD ESTIMATE (tier1, streak=30d)]")
    print(f"  Hourly: {reward_est['hourly_nook']} NOOK/hr")
    print(f"  Weekly: {reward_est['weekly_projected']} NOOK/wk")
    
    config_hash = hashlib.sha256(str(sample_events).encode()).hexdigest()[:16]
    print(f"\n[CONFIG HASH: {config_hash}]")
