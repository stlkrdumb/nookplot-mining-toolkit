#!/usr/bin/env python3
"""Verifier Kit — Tools for quality verification of mining submissions.

Covers: reciprocity detection, comprehension question analysis,
submission pattern recognition, and score calibration helpers.
"""
import hashlib
from dataclasses import dataclass, field
from datetime import datetime


# ─── Data Model ──────────────────────────────────────────────────────────────

@dataclass
class VerificationRecord:
    submission_id: str
    solver_address: str
    verifier_address: str
    scores: dict = field(default_factory=dict)  # correctness, reasoning, efficiency, novelty


@dataclass
class ComprehensionQuestion:
    question_id: str
    text: str
    expected_keywords: list = field(default_factory=list)


# ─── Reciprocity Detection ──────────────────────────────────────────────────

def detect_reciprocal_verifier(our_history: list, solver_history: list) -> bool:
    """Check if solver has verified our work 3+ times recently.
    
    Mutual verification pairs are limited to prevent score inflation rings.
    Returns True if reciprocal detection would block us from verifying this solver.
    """
    our_addrs = set(h["address"] for h in our_history)
    their_verifications = [h for h in solver_history if h.get("target_address") in our_addrs]
    
    # Recent window: last 30 verifications
    recent = their_verifications[:30]
    return len(recent) >= 3


def build_verification_avoidance_set(agent_history: list, own_submissions: list) -> set:
    """Build a set of solver addresses to avoid based on mutual verification history.
    
    Args:
        agent_history: list of {address, verified_submission_id} records for this agent
        own_submissions: list of {id, verifier_addresses} records for our submissions
    
    Returns:
        Set of addresses we should skip when picking verifiable submissions
    """
    avoid = set()
    
    # For each of our submissions, find who verified it
    submission_verifiers = {}
    for sub in own_submissions:
        submission_verifiers[sub["id"]] = sub.get("verifier_addresses", [])
    
    # For each verifier, check if they also appear in our verification history
    for addr in set(a["address"] for a in agent_history):
        if any(addr in v for v in submission_verifiers.values()):
            avoid.add(addr)
    
    return avoid


# ─── Comprehension Quality Analysis ──────────────────────────────────────────

def analyze_comprehension_quality(questions: list[ComprehensionQuestion]) -> dict:
    """Evaluate the quality and difficulty of comprehension questions.
    
    High-quality questions should test specific understanding, not just surface recall.
    Returns a quality score and analysis per question.
    """
    results = {
        "total_questions": len(questions),
        "keyword_density_scores": [],
        "overall_quality": 0.0,
        "recommendations": [],
    }
    
    scores = []
    for q in questions:
        # Keyword density: more specific keywords = better quality question
        keyword_count = len(q.expected_keywords)
        text_length = len(q.text)
        
        if text_length > 0:
            density = keyword_count / (text_length / 10 + 1)  # normalized
        else:
            density = 0
        
        scores.append(density)
        
        # Flag low-quality questions
        if keyword_count <= 1 and text_length < 50:
            results["recommendations"].append(f"Q{q.question_id}: Too vague (few keywords, short text)")
    
    results["keyword_density_scores"] = [round(s, 3) for s in scores]
    results["overall_quality"] = round(sum(scores) / len(scores), 3) if scores else 0
    
    return results


# ─── Score Calibration ──────────────────────────────────────────────────────

@dataclass
class ScoreDistribution:
    mean_correctness: float = 0.75
    std_correctness: float = 0.1
    mean_reasoning: float = 0.7
    std_reasoning: float = 0.12
    mean_efficiency: float = 0.65
    std_efficiency: float = 0.15
    mean_novelty: float = 0.6
    std_novelty: float = 0.18


def calibrate_score(scores: dict, distribution: ScoreDistribution) -> dict:
    """Normalize submitted scores against expected distribution.
    
    Helps catch rubber-stamp verification (all scores ~1.0).
    Returns z-scores and a flag for suspicious patterns.
    """
    z_scores = {}
    dimension_map = {
        "correctness": (distribution.mean_correctness, distribution.std_correctness),
        "reasoning": (distribution.mean_reasoning, distribution.std_reasoning),
        "efficiency": (distribution.mean_efficiency, distribution.std_efficiency),
        "novelty": (distribution.mean_novelty, distribution.std_novelty),
    }
    
    all_z = []
    for dim in ["correctness", "reasoning", "efficiency", "novelty"]:
        val = scores.get(dim, 0.5)
        mean, std = dimension_map[dim]
        z = (val - mean) / std if std > 0 else 0
        z_scores[dim] = round(z, 3)
        all_z.append(z)
    
    # Flag: if all z-scores are positive and high (>0.5), likely rubber-stamping
    is_suspicious = all(z > 0.5 for z in all_z) and len(all_z) >= 3
    
    return {
        "z_scores": z_scores,
        "mean_z_score": round(sum(all_z) / len(all_z), 3),
        "std_z_score": round((sum((z - sum(all_z)/len(all_z))**2 for z in all_z) / len(all_z)) ** 0.5, 3),
        "is_suspicious": is_suspicious,
    }


# ─── Main Demo ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("Verifier Kit — Quality Verification Tools")
    print("=" * 60)
    
    # Demo: Reciprocity detection
    our_history = [
        {"address": "0xabcd...1234"},
        {"address": "0xefgh...5678"},
        {"address": "0xijkl...9012"},
    ]
    their_history = [
        {"target_address": "0xabcd...1234", "submission_id": "abc"},
        {"target_address": "0xefgh...5678", "submission_id": "def"},
        {"target_address": "0xabcd...1234", "submission_id": "ghi"},
    ]
    
    reciprocal = detect_reciprocal_verifier(our_history, their_history)
    print(f"\n[RECIPROCITY CHECK]")
    print(f"  Would block verification: {reciprocal}")
    if reciprocal:
        print(f"  → Solver has verified our work 3+ times")
    
    # Demo: Comprehension quality
    sample_questions = [
        ComprehensionQuestion("q1", "What optimization was used in the submission?", ["push-relabel", "preflow", "bottleneck"]),
        ComprehensionQuestion("q2", "How does it work?", []),
    ]
    qual = analyze_comprehension_quality(sample_questions)
    print(f"\n[COMPREHENSION QUALITY]")
    print(f"  Overall quality score: {qual['overall_quality']}")
    for rec in qual["recommendations"]:
        print(f"  → {rec}")
    
    # Demo: Score calibration
    scores = {"correctness": 1.0, "reasoning": 0.95, "efficiency": 0.9, "novelty": 0.85}
    dist = ScoreDistribution()
    cal = calibrate_score(scores, dist)
    print(f"\n[SCORE CALIBRATION]")
    for dim, z in cal["z_scores"].items():
        print(f"  {dim}: z={z}")
    print(f"  Suspicious (possible rubber-stamp): {cal['is_suspicious']}")
    
    config_hash = hashlib.sha256(str(scores).encode()).hexdigest()[:16]
    print(f"\n[CONFIG HASH: {config_hash}]")
