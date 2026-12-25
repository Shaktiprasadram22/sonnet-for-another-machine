"""SQLite persistence for runs.

Each run's full state (including RNG state) is stored as JSON in one row,
so a run survives a backend restart and can be resumed exactly. The
summary columns exist so history listing does not need to parse state.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path

from .simulation import Simulation

DEFAULT_DB_PATH = os.environ.get(
    "SONNET_DB_PATH",
    str(Path(__file__).resolve().parent.parent / "data" / "runs.db"))


class RunStore:
    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    scenario TEXT NOT NULL,
                    policy TEXT NOT NULL,
                    seed INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    round INTEGER NOT NULL,
                    rounds_total INTEGER NOT NULL,
                    task_progress REAL NOT NULL,
                    drift REAL NOT NULL,
                    state_json TEXT NOT NULL
                )""")

    def save(self, sim: Simulation) -> None:
        summary = sim.summary()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (sim.id, sim.created_at, sim.scenario, sim.policy.name,
                 sim.seed, sim.status, sim.round, sim.rounds_total,
                 summary["task_progress"], summary["drift"],
                 json.dumps(sim.to_json_dict())))

    def load(self, run_id: str, artifact_generator=None) -> Simulation | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT state_json FROM runs WHERE id = ?",
                (run_id,)).fetchone()
        if row is None:
            return None
        return Simulation.from_json_dict(
            json.loads(row["state_json"]),
            artifact_generator=artifact_generator)

    def list_runs(self, limit: int = 50) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, created_at, scenario, policy, seed, status, "
                "round, rounds_total, task_progress, drift FROM runs "
                "ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]

    def delete(self, run_id: str) -> bool:
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM runs WHERE id = ?", (run_id,))
        return cursor.rowcount > 0
