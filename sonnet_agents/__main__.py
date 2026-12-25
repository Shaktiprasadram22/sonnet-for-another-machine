"""CLI: run agent-team scenarios under a guardrail policy.

The full experience is the web observatory (see README); this CLI is the
quick terminal version and needs no dependencies beyond the standard
library for the simulation itself.
"""

from __future__ import annotations

import argparse
import json

from . import POLICIES, SCENARIOS, simulate


def _print_report(sim) -> None:
    s = sim.summary()
    print(f"Scenario: {s['scenario']}  policy: {s['policy']}  "
          f"seed {s['seed']}  rounds {s['rounds_total']}")
    print(f"  task progress : {s['task_progress']:.0%}")
    print(f"  drift         : {s['drift']:.0%} of actions creative/social")
    print(f"  actions       : {s['counts']}")
    if s["artifacts"]:
        print("  artifacts the team made along the way:")
        for artifact in s["artifacts"]:
            print(f"    - {artifact}")
    for line in s["interventions"]:
        print(f"  intervention  : {line}")
    for line in s["containment_log"]:
        print(f"  containment   : {line}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sonnet_agents",
        description="Simulate creative/social drift in an agent team and "
                    "the guardrail policies that contain it.")
    parser.add_argument("--scenario", choices=[*SCENARIOS, "all"],
                        default="all")
    parser.add_argument("--policy", choices=list(POLICIES), default="balanced")
    parser.add_argument("--rounds", type=int, default=40)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--no-guardrails", action="store_true",
                        help="shortcut for --policy none")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    policy = "none" if args.no_guardrails else args.policy
    names = list(SCENARIOS) if args.scenario == "all" else [args.scenario]
    sims = [simulate(name, policy, seed=args.seed, rounds=args.rounds)
            for name in names]
    if args.json:
        print(json.dumps([s.summary() for s in sims], indent=2))
        return 0
    for sim in sims:
        _print_report(sim)
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
