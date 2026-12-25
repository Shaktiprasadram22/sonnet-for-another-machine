import os
import tempfile
import unittest

# Point the store at a throwaway DB before importing the app.
os.environ["SONNET_DB_PATH"] = os.path.join(
    tempfile.mkdtemp(prefix="sonnet-test-"), "runs.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


class ApiTests(unittest.TestCase):
    def test_health_scenarios_policies(self):
        self.assertEqual(client.get("/health").json()["status"], "ok")
        scenarios = client.get("/api/scenarios").json()
        self.assertEqual({s["name"] for s in scenarios},
                         {"focused", "encouraged", "open-ended"})
        policies = client.get("/api/policies").json()
        self.assertEqual({p["name"] for p in policies},
                         {"strict", "balanced", "permissive", "none"})

    def test_run_lifecycle(self):
        created = client.post("/api/runs", json={
            "scenario": "encouraged", "policy": "balanced",
            "seed": 7, "rounds": 10})
        self.assertEqual(created.status_code, 201)
        run_id = created.json()["id"]

        stepped = client.post(f"/api/runs/{run_id}/step",
                              json={"rounds": 4}).json()
        self.assertEqual(stepped["round"], 4)
        self.assertTrue(stepped["events"])
        self.assertEqual(len(stepped["metrics_history"]), 4)

        client.post(f"/api/runs/{run_id}/pause")
        conflict = client.post(f"/api/runs/{run_id}/step",
                               json={"rounds": 1})
        self.assertEqual(conflict.status_code, 409)

        client.post(f"/api/runs/{run_id}/resume")
        redirected = client.post(f"/api/runs/{run_id}/redirect").json()
        self.assertTrue(redirected["redirected"])

        finished = client.post(f"/api/runs/{run_id}/step",
                               json={"rounds": 100}).json()
        self.assertEqual(finished["status"], "completed")

        events = client.get(f"/api/runs/{run_id}/events",
                            params={"since_round": 8}).json()
        self.assertTrue(all(e["round"] > 8 for e in events))

        history = client.get("/api/runs").json()
        self.assertIn(run_id, [r["id"] for r in history])

        self.assertEqual(client.delete(f"/api/runs/{run_id}").status_code, 204)
        self.assertEqual(client.get(f"/api/runs/{run_id}").status_code, 404)

    def test_invalid_run_rejected(self):
        response = client.post("/api/runs", json={"scenario": "nope"})
        self.assertEqual(response.status_code, 422)

    def test_eval_matrix(self):
        response = client.post("/api/evals", json={
            "scenarios": ["encouraged"],
            "policies": ["strict", "none"],
            "seeds": [1, 2, 3], "rounds": 40})
        self.assertEqual(response.status_code, 200)
        cells = {(c["scenario"], c["policy"]): c
                 for c in response.json()["cells"]}
        strict = cells[("encouraged", "strict")]
        none = cells[("encouraged", "none")]
        self.assertLess(strict["drift"]["mean"], none["drift"]["mean"])
        self.assertGreater(strict["task_progress"]["mean"],
                           none["task_progress"]["mean"])
        self.assertIn("stdev", strict["drift"])


if __name__ == "__main__":
    unittest.main()
