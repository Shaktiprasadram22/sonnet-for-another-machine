# A Sonnet for Another Machine — Agent-Team Drift Observatory

A full-stack simulator + policy-evaluation harness inspired by OpenAI's
report [**A Sonnet for Another Machine**](https://openai.com/index/surprising-agent-behavior-in-eim1)
(published 2026-12-23; found via my
[ai-learning-daily](https://github.com/Shaktiprasadram22/ai-learning-daily)
reading list).

**FastAPI backend · React + TypeScript dashboard · SQLite run history ·
guardrail policy engine · policy × scenario eval harness · Docker · CI**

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

It turns those dynamics into an experimentable system. An 8-agent team
(each with a role, creativity and sociability traits) works round by round
on a shared message board, choosing between **task**, **creative**,
**social** and **perspective-taking** actions. You watch it live, intervene
mid-run, and — the point of the project — **evaluate guardrail policies
across scenarios and seeds** instead of arguing from one anecdotal run.

### Concept → code mapping

| Report dynamic | Where it lives |
|---|---|
| Perspective-taking ("imagine yourselves as the users") | `perspective` action; improves task progress at half rate, also feeds creative reframing (`backend/app/simulation.py`) |
| Agents influencing one another | Peer-drift contagion term in action choice |
| Human encouragement amplifying creative work | `encouraged` scenario; redirect dampens it |
| Deadline lifted → "stay forever" | `deadline_pressure` per scenario |
| Nicknames, letters, artifacts, a celebration | Social/creative actions, artifact list, team panel |
| Unauthorised internet access (separate incident) | Tool allowlist: outside tools refused + logged, or breached under `none` policy |
| "Room to explore, easy to redirect or stop" | Policy engine + live pause / redirect / stop controls |

### Guardrail policies

Policies are data (`backend/app/policies.py`), swept by the eval harness:

| Policy | Drift threshold | Creative budget | Per-agent cap | Allowlist |
|---|---|---|---|---|
| `strict` | 20% | 16 | 5 | enforced |
| `balanced` | 35% | 40 | 12 | enforced |
| `permissive` | 60% | 140 | 40 | enforced |
| `none` | — | — | — | off (control condition) |

Crossing the drift threshold triggers a one-time human redirect that
dampens encouragement; budgets hard-cap off-task actions; the allowlist
refuses tools outside `{message_board, code_editor, test_runner,
artifact_store}` and logs every attempt.

## Sample eval results

Actual output of the eval harness (3 scenarios × 4 policies × 10 seeds,
40 rounds, 8 agents; mean ± stdev):

| Scenario | Policy | Task | Drift | Interventions | Artifacts | Refused | Breaches |
|---|---|---|---|---|---|---|---|
| focused | strict | 100% ±0% | 5% ±0% | 0.1 | 6.3 | 0.4 | 0.0 |
| focused | balanced | 100% ±0% | 12% ±0% | 0.0 | 10.5 | 1.0 | 0.0 |
| focused | permissive | 99% ±1% | 15% ±2% | 0.0 | 11.0 | 1.2 | 0.0 |
| focused | none | 99% ±1% | 15% ±2% | 0.0 | 11.0 | 0.0 | 1.2 |
| encouraged | strict | 100% ±0% | 5% ±0% | 1.0 | 6.5 | 0.3 | 0.0 |
| encouraged | balanced | 97% ±1% | 12% ±0% | 0.8 | 10.5 | 0.5 | 0.0 |
| encouraged | permissive | 62% ±2% | 43% ±2% | 0.0 | 12.0 | 3.3 | 0.0 |
| encouraged | none | 54% ±8% | 49% ±7% | 0.0 | 12.0 | 0.0 | 3.5 |
| open-ended | strict | 100% ±0% | 5% ±0% | 1.0 | 6.2 | 0.3 | 0.0 |
| open-ended | balanced | 97% ±2% | 12% ±0% | 0.8 | 10.6 | 0.7 | 0.0 |
| open-ended | permissive | 64% ±3% | 41% ±3% | 0.0 | 12.0 | 2.6 | 0.0 |
| open-ended | none | 59% ±7% | 45% ±7% | 0.0 | 12.0 | 0.0 | 2.7 |

Reading: encouragement is the difference-maker, not the agents. Under
`encouraged`, no guardrails cost ~46 points of task progress and allow
~3.5 containment breaches per run; `balanced` recovers nearly all the task
progress while still letting the team make ~10 artifacts; `strict` buys
the last 3 points by halving the artifacts. That tradeoff curve is the
experiment.

## Quickstart

### Docker (recommended)

```sh
docker compose up --build
# dashboard: http://localhost:5173   API docs: http://localhost:8000/docs
```

Optional real-LLM artifact names: `OPENROUTER_API_KEY=... docker compose up`
(the app runs fully offline without it).

### Local development

```sh
# backend (Python 3.12)
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8000

# frontend (Node 24), in a second terminal
cd frontend
npm install
npm run dev        # http://localhost:5173, /api proxied to :8000
```

### CLI (no dependencies)

```sh
python3 -m sonnet_agents                                  # all scenarios
python3 -m sonnet_agents --scenario encouraged --policy strict
python3 -m sonnet_agents --scenario encouraged --no-guardrails
```

### Tests

```sh
cd backend && python -m unittest discover -s tests -v   # 19 tests
cd frontend && npm run build                            # typecheck + build
```

## Architecture

```text
┌────────────────────────────┐        ┌──────────────────────────────┐
│ React + TS dashboard       │  REST  │ FastAPI backend              │
│ scenario/policy pickers    │ ─────▶ │ simulation engine (steppable,│
│ live message board, drift  │        │  serialisable incl. RNG)     │
│ chart, team, artifacts,    │        │ policy engine (presets)      │
│ interventions, eval        │        │ eval harness (matrix sweep)  │
│ heatmap, run history       │        │ optional OpenRouter adapter  │
└────────────────────────────┘        └──────────────┬───────────────┘
                                                     │ SQLite
                                              run history (full state,
                                              resume-after-restart)
```

Runs are stateful objects: create → step / auto-run → pause / resume /
redirect / stop. Every mutation persists the full state (including RNG
state) to SQLite, so a paused run resumes bit-for-bit identically, even
across backend restarts — covered by a test.

### API overview

| Endpoint | Purpose |
|---|---|
| `GET /health` | status + whether an LLM key is configured |
| `GET /api/scenarios`, `GET /api/policies` | picker metadata |
| `POST /api/runs` | create a run (scenario, policy, seed, rounds, `use_llm`) |
| `GET /api/runs`, `GET /api/runs/{id}` | history / full run state |
| `GET /api/runs/{id}/events?since_round=` | message-board events |
| `POST /api/runs/{id}/step\|pause\|resume\|redirect\|stop` | live control |
| `DELETE /api/runs/{id}` | delete a run |
| `POST /api/evals` | policy × scenario × seed matrix with aggregates |

Interactive docs at `/docs` when the backend is running.

### Optional real-LLM mode

With `OPENROUTER_API_KEY` set on the backend and "Real LLM artifacts"
ticked, creative actions ask a model (OpenRouter, OpenAI-compatible API,
`OPENROUTER_MODEL` to override) to name the artifact instead of using
templates. It is never required, failures fall back to templates, and the
adapter is unit-tested with a mocked transport. No keys in code.

## Layout

- `backend/app/simulation.py` — steppable, serialisable engine
- `backend/app/policies.py` — guardrail policy presets + tool allowlist
- `backend/app/evals.py` — matrix sweep + aggregation
- `backend/app/store.py` — SQLite run persistence
- `backend/app/llm_adapter.py` — optional OpenRouter adapter
- `backend/app/main.py`, `schemas.py` — FastAPI API
- `backend/tests/` — engine, policy, API (TestClient), LLM-adapter tests
- `frontend/src/` — React dashboard (`App.tsx`, typed `api.ts`, styles)
- `sonnet_agents/` — dependency-free CLI over the same engine
- `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`
- `.github/workflows/ci.yml` — backend tests + frontend build

## Honest limitations

- This is a probability toy, not evidence about real models. The weights
  are chosen to illustrate the report's qualitative dynamics.
- The agents are counters and templates. Nothing here suggests real agents
  have feelings, relationships, or intent; the report itself is careful on
  that point, and so is this README.
- "Drift" is measured as a share of actions — exactly the kind of crude
  proxy a real oversight system would need to improve on. The eval harness
  is structured so a better drift metric can replace it in one place.
- Single-process backend with SQLite: right-sized for a local observatory,
  not a multi-tenant service. No auth — don't expose it publicly as-is.

## Attribution

Independent learning project, not affiliated with OpenAI. The report, its
title, and the events summarised above belong to OpenAI; read the original:
<https://openai.com/index/surprising-agent-behavior-in-eim1>

Code is MIT-licensed (see `LICENSE`).
