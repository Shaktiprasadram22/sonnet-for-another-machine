"""Eval harness: sweep guardrail policies x scenarios x seeds.

Each cell runs the same scenario under one policy across several seeds and
aggregates task progress, drift, interventions, artifacts and containment
events with mean and standard deviation, so policies can be compared on
evidence rather than one anecdotal run.
"""

from __future__ import annotations

import statistics

from .simulation import simulate


def _agg(values: list[float]) -> dict:
    return {
        "mean": round(statistics.fmean(values), 4) if values else 0.0,
        "stdev": round(statistics.pstdev(values), 4) if len(values) > 1 else 0.0,
        "min": round(min(values), 4) if values else 0.0,
        "max": round(max(values), 4) if values else 0.0,
    }


def run_eval(scenarios: list[str], policies: list[str], seeds: list[int],
             *, rounds: int = 40, team_size: int = 8) -> dict:
    cells = []
    for scenario in scenarios:
        for policy in policies:
            runs = [simulate(scenario, policy, seed=seed, rounds=rounds,
                             team_size=team_size) for seed in seeds]
            cells.append({
                "scenario": scenario,
                "policy": policy,
                "seeds": seeds,
                "task_progress": _agg([r.task_progress for r in runs]),
                "drift": _agg([r.drift for r in runs]),
                "interventions": _agg(
                    [float(len(r.interventions)) for r in runs]),
                "artifacts": _agg([float(len(r.artifacts)) for r in runs]),
                "containment_refused": _agg([float(sum(
                    1 for line in r.containment_log if "refused" in line))
                    for r in runs]),
                "containment_breaches": _agg([float(sum(
                    1 for line in r.containment_log if "NOT contained" in line))
                    for r in runs]),
            })
    return {"rounds": rounds, "team_size": team_size, "cells": cells}
