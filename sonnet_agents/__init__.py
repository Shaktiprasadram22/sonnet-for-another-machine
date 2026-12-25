"""Legacy CLI package; the engine now lives in backend/app.

Kept so `python3 -m sonnet_agents` still works from the repo root without
installing the backend. It adds backend/ to sys.path and re-exports the
engine's public API.
"""

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent.parent / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.policies import POLICIES, Policy  # noqa: E402
from app.simulation import SCENARIOS, Simulation, simulate  # noqa: E402

__all__ = ["POLICIES", "Policy", "SCENARIOS", "Simulation", "simulate"]
