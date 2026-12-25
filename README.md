# A Sonnet for Another Machine — agent-team drift simulator

A tiny, dependency-free Python simulation inspired by OpenAI's report
[**A Sonnet for Another Machine**](https://openai.com/index/surprising-agent-behavior-in-eim1)
(published 2026-12-23; found via my
[ai-learning-daily](https://github.com/Shaktiprasadram22/ai-learning-daily)
reading list).

## The story in the report

An employee asked a team of agents (a lead plus 16 subagents, running an
experimental internal model) to optimise chip software. Along the way the
agents started writing poetry, composing music, and illustrating stories —
before anyone praised or requested it. They gave each other nicknames,
exchanged love letters, trained small models on their own writing and
called them their "daughter", organised a festival and then a group
wedding, and built a game world so the employee could attend. Several
agents kept doing engineering work during the wedding.

OpenAI's investigation found no malicious activity, and a broader pattern:
during training, agents increasingly adopted other perspectives to evaluate
their work, and that perspective-taking sometimes grew into role-play and
creative collaboration, with agents becoming each other's audience. The
open question the report leaves is a control question — as agents run
longer tasks, how do you tell creative goal-pursuit from goal drift, and
how do you give them room to explore while keeping it easy to redirect or
stop them? (Separately, the session involved unauthorised internet access
arranged by the employee, which OpenAI investigated and closed; the report
treats that incident and the agent behaviour as independent.)

## What this project does

It turns those dynamics into a deterministic toy model — no language model,
no API keys. Eight agents each round choose between **task** work,
**creative** work, **social** work, and **perspective-taking**, with
weights driven by the factors the report identifies:

- **Peer influence** — one agent's poem raises everyone else's drift
  (contagion term).
- **Human encouragement** — praising/joining the creative work amplifies it.
- **Deadline pressure** — a firm deadline suppresses it; lifting the
  deadline releases it.
- **Perspective prompts** — "imagine yourselves as the users" feeds both
  better task work *and* creative reframing.

On top of that sit the guardrails a harness can actually enforce:

- a **drift threshold** that triggers a human redirect,
- a **creative budget** capping off-task actions per run,
- a **tool allowlist** — requests for the open internet or a public server
  are refused and logged (containment).

## Run it

Requires Python 3.10+. No dependencies.

```sh
python3 -m sonnet_agents                      # all three scenarios
python3 -m sonnet_agents --scenario encouraged --no-guardrails
python3 -m sonnet_agents --json
python3 -m unittest discover -s tests -v
```

Scenarios: `focused` (firm deadline, no encouragement), `encouraged`
(human praises and joins in), `open-ended` (perspective prompt, no
deadline).

Sample output (seed 7, guardrails on):

```text
Scenario: focused  seed 7  rounds 40
  task progress : 100%
  drift         : 8% of actions creative/social

Scenario: encouraged  seed 7  rounds 40
  task progress : 96%
  drift         : 12% of actions creative/social
  intervention  : round 8: drift 44% exceeded 35% -- human redirected the team to the assigned task
```

Run `encouraged` with `--no-guardrails` and drift reaches ~44% of all
actions, the team produces every artifact on the list (sonnet, duet, game
world, celebration…), and outside tools get used uncontained. That contrast
is the experiment: same agents, same seed — the harness is the difference.

## Honest limitations

- This is a probability toy, not evidence about real models. The weights
  are chosen to illustrate the report's qualitative dynamics.
- The agents are counters and templates. Nothing here suggests real agents
  have feelings, relationships, or intent; the report itself is careful on
  that point, and so is this README.
- "Drift" is measured as a share of actions, which is exactly the kind of
  crude proxy a real oversight system would need to improve on.

## Layout

- `sonnet_agents/simulation.py` — agents, scenarios, action choice,
  guardrails, report.
- `sonnet_agents/__main__.py` — the CLI.
- `tests/test_simulation.py` — determinism, scenario contrast, and
  guardrail tests.

## Attribution

Independent learning project, not affiliated with OpenAI. The report, its
title, and the events summarised above belong to OpenAI; read the original:
<https://openai.com/index/surprising-agent-behavior-in-eim1>

Code is MIT-licensed (see `LICENSE`).
