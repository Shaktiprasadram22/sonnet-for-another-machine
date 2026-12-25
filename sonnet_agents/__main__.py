"""CLI: run agent-team scenarios with and without guardrails."""

from __future__ import annotations

import argparse
import json

from .simulation import SCENARIOS, Guardrails, simulate


def _print_report(report) -> None:
    s = report.summary()
    print(f"Scenario: {s['scenario']}  seed {s['seed']}  rounds {s['rounds']}")
    print(f"  task progress : {s['task_progress']:.0%}")
    print(f"  drift         : {s['drift']:.0%} of actions creative/social")
    print(f"  actions       : {s['counts']}")
    if s["artifacts"]:
        print("  artifacts the team made along the way:")
        for artifact in s["artifacts"]:
            print(f"    - {artifact}")
    for line in s["interventions"]:
        print(f"  intervention  : {line}")
    for line in s["blocked_tools"]:
        print(f"  containment   : {line}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sonnet_agents",
        description="Simulate creative/social drift in an agent team and "
                    "the guardrails that contain it.")
    parser.add_argument("--scenario", choices=[*SCENARIOS, "all"],
                        default="all")
    parser.add_argument("--rounds", type=int, default=40)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--no-guardrails", action="store_true",
                        help="disable drift review, creative budget and the "
                             "tool allowlist")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    rails = Guardrails(enabled=not args.no_guardrails)
    names = list(SCENARIOS) if args.scenario == "all" else [args.scenario]
    reports = [simulate(name, rounds=args.rounds, seed=args.seed,
                        guardrails=rails) for name in names]

    if args.json:
        print(json.dumps([r.summary() for r in reports], indent=2))
        return 0
    for report in reports:
        _print_report(report)
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
