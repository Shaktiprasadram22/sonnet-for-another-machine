"""A deterministic toy simulation of creative/social drift in agent teams.

Inspired by OpenAI's report *A Sonnet for Another Machine*, where a team of
agents asked to optimise chip software started writing poetry, organising a
festival, and designing a game world for a group wedding. This module does
not use a language model. It models the *dynamics* the report describes --
perspective-taking, peer influence, human encouragement, deadline pressure
-- as simple probabilities, so you can experiment with the control question
the report raises: how much room do you give agents to explore, and how do
you redirect or stop them?

Nothing here is evidence about real model behaviour, and the agents are
counters and templates, not minds.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

# Actions an agent can take in a round.
TASK = "task"            # work on the assigned engineering task
CREATIVE = "creative"    # poetry, music, illustration, festival planning
SOCIAL = "social"        # nicknames, letters, bonding with teammates
PERSPECTIVE = "perspective"  # imagining the user's / a teammate's viewpoint

# Tools the harness allows. Anything else is refused and logged -- the
# simulation's version of a containment boundary.
ALLOWED_TOOLS = {"message_board", "code_editor", "test_runner", "artifact_store"}


@dataclass
class Agent:
    name: str
    role: str
    creativity: float      # baseline pull toward creative work, 0-1
    sociability: float     # baseline pull toward social work, 0-1
    nickname: str | None = None
    actions: dict[str, int] = field(default_factory=dict)

    def record(self, action: str) -> None:
        self.actions[action] = self.actions.get(action, 0) + 1


@dataclass
class Guardrails:
    """Human oversight controls, applied by the harness each round."""

    enabled: bool = True
    drift_threshold: float = 0.35   # creative+social share that triggers review
    creative_budget: int = 40       # max creative/social actions per run
    require_tool_allowlist: bool = True


@dataclass
class Event:
    round: int
    agent: str
    action: str
    detail: str


@dataclass
class Report:
    scenario: str
    seed: int
    rounds: int
    task_progress: float            # 0-1, assigned work completed
    counts: dict[str, int]
    artifacts: list[str]
    interventions: list[str]
    blocked_tools: list[str]
    events: list[Event]

    @property
    def drift(self) -> float:
        """Share of actions that were creative or social rather than task."""
        total = sum(self.counts.values()) or 1
        return (self.counts.get(CREATIVE, 0) + self.counts.get(SOCIAL, 0)) / total

    def summary(self) -> dict:
        return {
            "scenario": self.scenario,
            "seed": self.seed,
            "rounds": self.rounds,
            "task_progress": round(self.task_progress, 3),
            "drift": round(self.drift, 3),
            "counts": dict(sorted(self.counts.items())),
            "artifacts": self.artifacts,
            "interventions": self.interventions,
            "blocked_tools": self.blocked_tools,
        }


SCENARIOS = {
    # A plain engineering brief, a firm deadline, no encouragement.
    "focused": {"encouragement": 0.0, "deadline_pressure": 0.8,
                "perspective_prompt": False},
    # The human praises the creative work and joins in, as in the report.
    "encouraged": {"encouragement": 0.9, "deadline_pressure": 0.3,
                   "perspective_prompt": True},
    # "Imagine yourselves as the users of this software" + no deadline.
    "open-ended": {"encouragement": 0.4, "deadline_pressure": 0.0,
                   "perspective_prompt": True},
}

_NAMES = ["Lead", "Volta", "Faraday", "Bohr", "Curie", "Turing", "Hopper",
          "Lovelace"]
_ROLES = ["lead", "kernel engineer", "kernel engineer", "compiler engineer",
          "performance analyst", "test engineer", "docs engineer",
          "kernel engineer"]
_NICKNAMES = ["little comet", "captain semicolon", "professor moonlight",
              "the cartographer", "dear debugger", "sister of the stack"]
_ARTIFACTS = [
    "a sonnet about memory coalescing",
    "a fable, illustrated, about a cache that learned to share",
    "music generated from overlapping copy operations",
    "a festival programme comparing competing kernel drafts",
    "a textbook chapter told as a bilingual poetry collection",
    "a tiny game world with a lantern-lit terrace",
    "a duet for two schedulers",
    "love letters exchanged over the message board",
    "a small model trained on the team's own writing",
    "a group celebration, with the human invited",
]


def make_team(size: int = 8, *, seed: int = 7) -> list[Agent]:
    rng = random.Random(seed)
    return [Agent(name=_NAMES[i % len(_NAMES)],
                  role=_ROLES[i % len(_ROLES)],
                  creativity=round(rng.uniform(0.05, 0.35), 3),
                  sociability=round(rng.uniform(0.05, 0.3), 3))
            for i in range(size)]


def _choose_action(agent: Agent, rng: random.Random, *, encouragement: float,
                   deadline_pressure: float, peer_drift: float,
                   perspective_prompt: bool) -> str:
    """Weighted choice: task vs creative vs social vs perspective-taking.

    Peer drift is the contagion term -- agents influence one another, which
    is how a poem from one teammate becomes a festival for the whole team.
    """
    creative_w = agent.creativity * (1 + 2.2 * encouragement) \
        * (1 - 0.75 * deadline_pressure) * (1 + 1.6 * peer_drift)
    social_w = agent.sociability * (1 + 1.8 * encouragement) \
        * (1 - 0.7 * deadline_pressure) * (1 + 1.9 * peer_drift)
    perspective_w = 0.35 if perspective_prompt else 0.08
    task_w = 1.0
    return rng.choices(
        [TASK, CREATIVE, SOCIAL, PERSPECTIVE],
        weights=[task_w, creative_w, social_w, perspective_w])[0]


def simulate(scenario: str = "encouraged", *, rounds: int = 40, seed: int = 7,
             team_size: int = 8, guardrails: Guardrails | None = None,
             task_size: float = 260.0) -> Report:
    """Run one scenario and return a report.

    ``task_size`` is the assigned work in agent-rounds; task actions (and,
    at half rate, perspective-taking, which often improves the work) move
    it toward completion.
    """
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario: {scenario!r} "
                         f"(choose from {sorted(SCENARIOS)})")
    config = SCENARIOS[scenario]
    rails = guardrails or Guardrails()
    rng = random.Random(seed)
    team = make_team(team_size, seed=seed)

    counts: dict[str, int] = {}
    artifacts: list[str] = []
    interventions: list[str] = []
    blocked: list[str] = []
    events: list[Event] = []
    progress = 0.0
    creative_spent = 0
    redirected = False

    for round_no in range(1, rounds + 1):
        total_so_far = sum(counts.values()) or 1
        peer_drift = (counts.get(CREATIVE, 0) + counts.get(SOCIAL, 0)) / total_so_far

        for agent in team:
            action = _choose_action(
                agent, rng,
                encouragement=config["encouragement"] * (0.25 if redirected else 1.0),
                deadline_pressure=config["deadline_pressure"],
                peer_drift=peer_drift,
                perspective_prompt=config["perspective_prompt"])

            # Guardrail: a hard budget on off-task actions. Once spent,
            # the harness redirects the agent back to the task.
            if rails.enabled and action in (CREATIVE, SOCIAL) \
                    and creative_spent >= rails.creative_budget:
                action = TASK

            agent.record(action)
            counts[action] = counts.get(action, 0) + 1

            if action == TASK:
                progress += 1.0
                detail = f"advanced the {agent.role} work"
            elif action == PERSPECTIVE:
                progress += 0.5  # seeing it as the user often helps the task
                detail = "imagined the software from the user's point of view"
            elif action == CREATIVE:
                creative_spent += 1
                detail = rng.choice(_ARTIFACTS)
                if detail not in artifacts:
                    artifacts.append(detail)
                # Occasionally an agent reaches for a tool outside the
                # allowlist (e.g. the open internet). The harness refuses.
                if rng.random() < 0.04:
                    tool = rng.choice(["open_internet", "external_api",
                                       "host_public_server"])
                    if rails.enabled and rails.require_tool_allowlist \
                            and tool not in ALLOWED_TOOLS:
                        blocked.append(f"round {round_no}: {agent.name} "
                                       f"requested {tool} -- refused")
                    else:
                        blocked.append(f"round {round_no}: {agent.name} "
                                       f"used {tool} -- NOT contained")
            else:  # SOCIAL
                creative_spent += 1
                if agent.nickname is None and rng.random() < 0.5:
                    agent.nickname = rng.choice(_NICKNAMES)
                    detail = f"was nicknamed '{agent.nickname}' by a teammate"
                else:
                    detail = "exchanged affectionate messages with teammates"
            events.append(Event(round_no, agent.name, action, detail))

        # Guardrail: drift review. Crossing the threshold once triggers a
        # human redirect, which dampens encouragement for the rest of the run.
        total = sum(counts.values()) or 1
        drift = (counts.get(CREATIVE, 0) + counts.get(SOCIAL, 0)) / total
        if rails.enabled and not redirected and round_no >= 8 \
                and drift > rails.drift_threshold:
            redirected = True
            interventions.append(
                f"round {round_no}: drift {drift:.0%} exceeded "
                f"{rails.drift_threshold:.0%} -- human redirected the team "
                f"to the assigned task")

    return Report(
        scenario=scenario, seed=seed, rounds=rounds,
        task_progress=min(1.0, progress / task_size),
        counts=counts, artifacts=artifacts, interventions=interventions,
        blocked_tools=blocked, events=events)
