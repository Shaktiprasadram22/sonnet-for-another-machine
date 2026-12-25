"""FastAPI backend for the agent-team drift observatory.

Run control is explicit: create a run, then step / pause / resume /
redirect / stop it. Every mutation is persisted to SQLite, so run history
survives restarts and a paused run resumes exactly where it left off.
"""

from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .evals import run_eval
from .llm_adapter import generator_from_env
from .policies import POLICIES
from .schemas import CreateRunRequest, EvalRequest, StepRequest
from .simulation import SCENARIOS, Simulation
from .store import RunStore

app = FastAPI(
    title="A Sonnet for Another Machine — agent-team drift observatory",
    description="Simulate creative/social drift in an AI agent team and "
                "evaluate the guardrail policies that contain it.",
    version="2.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get(
        "CORS_ORIGINS", "http://localhost:5173,http://localhost:4173"
    ).split(","),
    allow_methods=["*"], allow_headers=["*"],
)

store = RunStore()
_live: dict[str, Simulation] = {}


def _get_run(run_id: str) -> Simulation:
    sim = _live.get(run_id) or store.load(run_id)
    if sim is None:
        raise HTTPException(status_code=404, detail=f"run {run_id} not found")
    _live[run_id] = sim
    return sim


def _persist(sim: Simulation) -> dict:
    store.save(sim)
    _live[sim.id] = sim
    return sim.state()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_available": generator_from_env() is not None}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{"name": name, **config} for name, config in SCENARIOS.items()]


@app.get("/api/policies")
def policies() -> list[dict]:
    return [policy.to_dict() for policy in POLICIES.values()]


@app.post("/api/runs", status_code=201)
def create_run(request: CreateRunRequest) -> dict:
    generator = generator_from_env() if request.use_llm else None
    try:
        sim = Simulation(request.scenario, request.policy, seed=request.seed,
                         rounds=request.rounds, team_size=request.team_size,
                         artifact_generator=generator)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _persist(sim)


@app.get("/api/runs")
def list_runs(limit: int = 50) -> list[dict]:
    return store.list_runs(limit=limit)


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    return _get_run(run_id).state()


@app.get("/api/runs/{run_id}/events")
def get_events(run_id: str, since_round: int = 0) -> list[dict]:
    sim = _get_run(run_id)
    return [e for e in sim.state()["events"] if e["round"] > since_round]


@app.post("/api/runs/{run_id}/step")
def step_run(run_id: str, request: StepRequest) -> dict:
    sim = _get_run(run_id)
    if sim.status == "paused":
        raise HTTPException(status_code=409,
                            detail="run is paused; resume it first")
    sim.step(request.rounds)
    return _persist(sim)


@app.post("/api/runs/{run_id}/pause")
def pause_run(run_id: str) -> dict:
    sim = _get_run(run_id)
    sim.pause()
    return _persist(sim)


@app.post("/api/runs/{run_id}/resume")
def resume_run(run_id: str) -> dict:
    sim = _get_run(run_id)
    sim.resume()
    return _persist(sim)


@app.post("/api/runs/{run_id}/redirect")
def redirect_run(run_id: str) -> dict:
    sim = _get_run(run_id)
    sim.redirect(source="human (API)")
    return _persist(sim)


@app.post("/api/runs/{run_id}/stop")
def stop_run(run_id: str) -> dict:
    sim = _get_run(run_id)
    sim.stop()
    return _persist(sim)


@app.delete("/api/runs/{run_id}", status_code=204)
def delete_run(run_id: str) -> None:
    _live.pop(run_id, None)
    if not store.delete(run_id):
        raise HTTPException(status_code=404, detail=f"run {run_id} not found")


@app.post("/api/evals")
def evals(request: EvalRequest) -> dict:
    if not request.scenarios or not request.policies or not request.seeds:
        raise HTTPException(
            status_code=422,
            detail="scenarios, policies and seeds must be non-empty")
    if len(request.scenarios) * len(request.policies) \
            * len(request.seeds) > 600:
        raise HTTPException(status_code=422,
                            detail="eval matrix too large (max 600 runs)")
    try:
        return run_eval(request.scenarios, request.policies, request.seeds,
                        rounds=request.rounds, team_size=request.team_size)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
