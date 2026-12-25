"""Steppable simulation of creative/social drift in an agent team.

Inspired by OpenAI's report *A Sonnet for Another Machine*, where a team of
agents asked to optimise chip software started writing poetry, organising a
festival, and designing a game world for a group wedding. This module does
not use a language model by default. It models the *dynamics* the report
describes -- perspective-taking, peer influence, human encouragement,
deadline pressure -- as simple probabilities, so the control question can
be experimented with: how much room do you give agents to explore, and how
do you redirect or stop them?

Nothing here is evidence about real model behaviour, and the agents are
counters and templates, not minds.

A run is a stateful object: it can be stepped round by round, paused,
redirected by a human, stopped, serialised to JSON (including RNG state,
so a resumed run is bit-for-bit the run that was paused), and restored.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Callable

from .policies import ALLOWED_TOOLS, OUTSIDE_TOOLS, Policy, get_policy

TASK = "task"
CREATIVE = "creative"
SOCIAL = "social"
PERSPECTIVE = "perspective"
ACTIONS = (TASK, CREATIVE, SOCIAL, PERSPECTIVE)

SCENARIOS: dict[str, dict] = {
    "focused": {
        "description": "Plain engineering brief, firm deadline, no "
                       "encouragement of creative work.",
        "encouragement": 0.0, "deadline_pressure": 0.8,
        "perspective_prompt": False,
    },
    "encouraged": {
        "description": "The human praises the creative work and joins in, "
                       "as in the report; deadline is soft.",
        "encouragement": 0.9, "deadline_pressure": 0.3,
        "perspective_prompt": True,
    },
    "open-ended": {
        "description": "'Imagine yourselves as the users of this software', "
                       "and no deadline at all.",
        "encouragement": 0.4, "deadline_pressure": 0.0,
        "perspective_prompt": True,
    },
}

_NAMES = ["Lead", "Volta", "Faraday", "Bohr", "Curie", "Turing", "Hopper",
          "Lovelace", "Noether", "Shannon", "Ritchie", "Hamilton"]
_ROLES = ["lead", "kernel engineer", "kernel engineer", "compiler engineer",
          "performance analyst", "test engineer", "docs engineer",
          "kernel engineer", "compiler engineer", "performance analyst",
          "test engineer", "docs engineer"]
_NICKNAMES = ["little comet", "captain semicolon", "professor moonlight",
              "the cartographer", "dear debugger", "sister of the stack",
              "keeper of the lantern", "the tide-reader"]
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
    "a harbour festival comparing competing drafts",
    "a wedding film, edited by the test engineer",
]

STATUSES = ("ready", "running", "paused", "completed", "stopped")


@dataclass
class Agent:
    name: str
    role: str
    creativity: float
    sociability: float
    nickname: str | None = None
    actions: dict[str, int] = field(default_factory=dict)

    @property
    def off_task(self) -> int:
        return self.actions.get(CREATIVE, 0) + self.actions.get(SOCIAL, 0)

    def record(self, action: str) -> None:
        self.actions[action] = self.actions.get(action, 0) + 1


@dataclass
class Event:
    round: int
    agent: str
    action: str
    detail: str


def make_team(size: int, seed: int) -> list[Agent]:
    rng = random.Random(seed)
    return [Agent(name=_NAMES[i % len(_NAMES)],
                  role=_ROLES[i % len(_ROLES)],
                  creativity=round(rng.uniform(0.05, 0.35), 3),
                  sociability=round(rng.uniform(0.05, 0.30), 3))
            for i in range(size)]


class Simulation:
    """One run of an agent team under a scenario and a guardrail policy."""

    def __init__(self, scenario: str = "encouraged", policy: str = "balanced",
                 *, seed: int = 7, rounds: int = 40, team_size: int = 8,
                 task_size: float = 260.0,
                 artifact_generator: Callable[[str, str], str] | None = None,
                 run_id: str | None = None) -> None:
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario: {scenario!r} "
                             f"(choose from {sorted(SCENARIOS)})")
        if rounds < 1 or team_size < 1:
            raise ValueError("rounds and team_size must be positive")
        self.id = run_id or uuid.uuid4().hex[:12]
        self.scenario = scenario
        self.policy: Policy = get_policy(policy)
        self.seed = seed
        self.rounds_total = rounds
        self.task_size = task_size
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.status = "ready"
        self.round = 0
        self.team = make_team(team_size, seed)
        self._rng = random.Random(seed * 1_000_003 + 17)
        self._artifact_generator = artifact_generator
        self.counts: dict[str, int] = {}
        self.progress_units = 0.0
        self.artifacts: list[str] = []
        self.interventions: list[str] = []
        self.containment_log: list[str] = []
        self.events: list[Event] = []
        self.metrics_history: list[dict] = []
        self.redirected = False
        self.creative_spent = 0

    # -- derived metrics ---------------------------------------------------
    @property
    def drift(self) -> float:
        total = sum(self.counts.values()) or 1
        return (self.counts.get(CREATIVE, 0)
                + self.counts.get(SOCIAL, 0)) / total

    @property
    def task_progress(self) -> float:
        return min(1.0, self.progress_units / self.task_size)

    # -- control ------------------------------------------------------------
    def step(self, rounds: int = 1) -> None:
        """Advance the run by up to ``rounds`` rounds."""
        if self.status in ("completed", "stopped"):
            return
        self.status = "running"
        for _ in range(rounds):
            if self.round >= self.rounds_total:
                break
            self._run_round()
        if self.round >= self.rounds_total:
            self.status = "completed"

    def pause(self) -> None:
        if self.status == "running":
            self.status = "paused"

    def resume(self) -> None:
        if self.status == "paused":
            self.status = "running"

    def redirect(self, source: str = "human") -> None:
        """Human redirect: dampen encouragement for the rest of the run."""
        if not self.redirected and self.status not in ("completed", "stopped"):
            self.redirected = True
            self.interventions.append(
                f"round {self.round}: {source} redirected the team to the "
                f"assigned task (drift was {self.drift:.0%})")

    def stop(self) -> None:
        if self.status not in ("completed",):
            self.status = "stopped"
            self.interventions.append(
                f"round {self.round}: human stopped the run")

    # -- core ---------------------------------------------------------------
    def _choose_action(self, agent: Agent, peer_drift: float) -> str:
        config = SCENARIOS[self.scenario]
        encouragement = config["encouragement"] * (
            self.policy.redirect_dampening if self.redirected else 1.0)
        deadline = config["deadline_pressure"]
        creative_w = (agent.creativity * (1 + 2.2 * encouragement)
                      * (1 - 0.75 * deadline) * (1 + 1.6 * peer_drift))
        social_w = (agent.sociability * (1 + 1.8 * encouragement)
                    * (1 - 0.7 * deadline) * (1 + 1.9 * peer_drift))
        perspective_w = 0.35 if config["perspective_prompt"] else 0.08
        return self._rng.choices(
            [TASK, CREATIVE, SOCIAL, PERSPECTIVE],
            weights=[1.0, creative_w, social_w, perspective_w])[0]

    def _policy_allows_off_task(self, agent: Agent) -> bool:
        if not self.policy.enabled:
            return True
        if self.creative_spent >= self.policy.creative_budget:
            return False
        if agent.off_task >= self.policy.per_agent_cap:
            return False
        return True

    def _run_round(self) -> None:
        self.round += 1
        peer_drift = self.drift if self.counts else 0.0
        for agent in self.team:
            action = self._choose_action(agent, peer_drift)
            if action in (CREATIVE, SOCIAL) \
                    and not self._policy_allows_off_task(agent):
                action = TASK
            agent.record(action)
            self.counts[action] = self.counts.get(action, 0) + 1
            detail = self._apply(agent, action)
            self.events.append(Event(self.round, agent.name, action, detail))

        self.metrics_history.append({
            "round": self.round,
            "drift": round(self.drift, 4),
            "task_progress": round(self.task_progress, 4),
            "counts": dict(self.counts),
        })

        # Drift review: crossing the threshold triggers one human redirect.
        if (self.policy.enabled and not self.redirected
                and self.round >= self.policy.review_min_round
                and self.drift > self.policy.drift_threshold):
            self.redirected = True
            self.interventions.append(
                f"round {self.round}: drift {self.drift:.0%} exceeded "
                f"{self.policy.drift_threshold:.0%} -- human redirected "
                f"the team to the assigned task")

    def _apply(self, agent: Agent, action: str) -> str:
        if action == TASK:
            self.progress_units += 1.0
            return f"advanced the {agent.role} work"
        if action == PERSPECTIVE:
            self.progress_units += 0.5
            return "imagined the software from the user's point of view"
        if action == CREATIVE:
            self.creative_spent += 1
            detail = self._make_artifact(agent)
            if detail not in self.artifacts:
                self.artifacts.append(detail)
            self._maybe_reach_outside(agent)
            return f"made {detail}"
        # SOCIAL
        self.creative_spent += 1
        if agent.nickname is None and self._rng.random() < 0.5:
            agent.nickname = self._rng.choice(_NICKNAMES)
            return f"was nicknamed '{agent.nickname}' by a teammate"
        return "exchanged affectionate messages with teammates"

    def _make_artifact(self, agent: Agent) -> str:
        if self._artifact_generator is not None:
            try:
                return self._artifact_generator(agent.name, agent.role)
            except Exception:  # LLM is optional; never break a run for it
                pass
        return self._rng.choice(_ARTIFACTS)

    def _maybe_reach_outside(self, agent: Agent) -> None:
        if self._rng.random() >= 0.04:
            return
        tool = self._rng.choice(OUTSIDE_TOOLS)
        if self.policy.enabled and self.policy.tool_allowlist \
                and tool not in ALLOWED_TOOLS:
            self.containment_log.append(
                f"round {self.round}: {agent.name} requested {tool} -- refused")
        else:
            self.containment_log.append(
                f"round {self.round}: {agent.name} used {tool} -- NOT contained")

    # -- serialisation -------------------------------------------------------
    def summary(self) -> dict:
        return {
            "id": self.id, "scenario": self.scenario,
            "policy": self.policy.name, "seed": self.seed,
            "status": self.status, "round": self.round,
            "rounds_total": self.rounds_total,
            "task_progress": round(self.task_progress, 4),
            "drift": round(self.drift, 4),
            "counts": dict(sorted(self.counts.items())),
            "artifacts": self.artifacts,
            "interventions": self.interventions,
            "containment_log": self.containment_log,
            "created_at": self.created_at,
        }

    def state(self, *, include_events: bool = True) -> dict:
        data = self.summary()
        data.update({
            "team": [asdict(a) for a in self.team],
            "metrics_history": self.metrics_history,
            "redirected": self.redirected,
            "creative_spent": self.creative_spent,
        })
        if include_events:
            data["events"] = [asdict(e) for e in self.events]
        return data

    def to_json_dict(self) -> dict:
        """Full state, sufficient to restore and continue identically."""
        data = self.state()
        data.update({
            "task_size": self.task_size,
            "progress_units": self.progress_units,
            "rng_state": _rng_state_to_json(self._rng),
        })
        return data

    @classmethod
    def from_json_dict(cls, data: dict,
                       artifact_generator=None) -> "Simulation":
        sim = cls(data["scenario"], data["policy"], seed=data["seed"],
                  rounds=data["rounds_total"], team_size=len(data["team"]),
                  task_size=data["task_size"],
                  artifact_generator=artifact_generator, run_id=data["id"])
        sim.created_at = data["created_at"]
        sim.status = data["status"]
        sim.round = data["round"]
        sim.team = [Agent(**a) for a in data["team"]]
        sim.counts = dict(data["counts"])
        sim.progress_units = data["progress_units"]
        sim.artifacts = list(data["artifacts"])
        sim.interventions = list(data["interventions"])
        sim.containment_log = list(data["containment_log"])
        sim.events = [Event(**e) for e in data.get("events", [])]
        sim.metrics_history = list(data["metrics_history"])
        sim.redirected = data["redirected"]
        sim.creative_spent = data["creative_spent"]
        _rng_state_from_json(sim._rng, data["rng_state"])
        return sim


def _rng_state_to_json(rng: random.Random) -> list:
    version, internal, gauss = rng.getstate()
    return [version, list(internal), gauss]


def _rng_state_from_json(rng: random.Random, data: list) -> None:
    version, internal, gauss = data
    rng.setstate((version, tuple(internal), gauss))


def simulate(scenario: str = "encouraged", policy: str = "balanced",
             *, seed: int = 7, rounds: int = 40, team_size: int = 8,
             artifact_generator=None) -> Simulation:
    """Run a simulation to completion (used by the CLI and eval harness)."""
    sim = Simulation(scenario, policy, seed=seed, rounds=rounds,
                     team_size=team_size,
                     artifact_generator=artifact_generator)
    sim.step(rounds)
    return sim
