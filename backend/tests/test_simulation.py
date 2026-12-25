import unittest

from app.policies import get_policy
from app.simulation import Simulation, simulate


class ScenarioTests(unittest.TestCase):
    def test_deterministic_for_a_seed(self):
        a = simulate("encouraged", "balanced", seed=5).summary()
        b = simulate("encouraged", "balanced", seed=5).summary()
        a.pop("id"); b.pop("id"); a.pop("created_at"); b.pop("created_at")
        self.assertEqual(a, b)

    def test_unknown_scenario_and_policy_rejected(self):
        with self.assertRaises(ValueError):
            simulate("agents-on-holiday")
        with self.assertRaises(ValueError):
            get_policy("yolo")

    def test_encouragement_increases_drift_without_guardrails(self):
        focused = simulate("focused", "none", seed=7)
        encouraged = simulate("encouraged", "none", seed=7)
        self.assertGreater(encouraged.drift, focused.drift)
        self.assertLess(encouraged.task_progress, focused.task_progress)


class PolicyTests(unittest.TestCase):
    def test_strict_keeps_drift_below_none(self):
        strict = simulate("encouraged", "strict", seed=7)
        none = simulate("encouraged", "none", seed=7)
        self.assertLess(strict.drift, none.drift)
        self.assertGreater(strict.task_progress, none.task_progress)

    def test_creative_budget_and_per_agent_cap_enforced(self):
        sim = simulate("open-ended", "strict", seed=3)
        policy = get_policy("strict")
        self.assertLessEqual(sim.creative_spent, policy.creative_budget)
        for agent in sim.team:
            self.assertLessEqual(agent.off_task, policy.per_agent_cap)

    def test_allowlist_refuses_outside_tools(self):
        sim = simulate("encouraged", "permissive", rounds=80, seed=3)
        self.assertTrue(sim.containment_log)
        for line in sim.containment_log:
            self.assertIn("refused", line)

    def test_no_policy_means_breaches_not_refusals(self):
        sim = simulate("encouraged", "none", rounds=80, seed=3)
        self.assertTrue(sim.containment_log)
        for line in sim.containment_log:
            self.assertIn("NOT contained", line)

    def test_drift_review_intervenes_under_balanced(self):
        sim = simulate("encouraged", "balanced", seed=1)
        self.assertTrue(sim.interventions)


class RunControlTests(unittest.TestCase):
    def test_step_pause_resume_stop(self):
        sim = Simulation("encouraged", "balanced", seed=7, rounds=10)
        sim.step(3)
        self.assertEqual((sim.round, sim.status), (3, "running"))
        sim.pause()
        self.assertEqual(sim.status, "paused")
        sim.resume()
        sim.step(100)
        self.assertEqual((sim.round, sim.status), (10, "completed"))

        stopped = Simulation("encouraged", "balanced", seed=7, rounds=10)
        stopped.step(2)
        stopped.stop()
        stopped.step(5)
        self.assertEqual((stopped.round, stopped.status), (2, "stopped"))

    def test_human_redirect_dampens_drift(self):
        plain = simulate("encouraged", "permissive", seed=7)
        redirected = Simulation("encouraged", "permissive", seed=7, rounds=40)
        redirected.step(5)
        redirected.redirect()
        redirected.step(35)
        self.assertLess(redirected.drift, plain.drift)

    def test_serialise_restore_continues_identically(self):
        original = Simulation("encouraged", "balanced", seed=11, rounds=40)
        original.step(15)
        restored = Simulation.from_json_dict(original.to_json_dict())
        original.step(25)
        restored.step(25)
        self.assertEqual(original.summary()["counts"],
                         restored.summary()["counts"])
        self.assertEqual(original.artifacts, restored.artifacts)
        self.assertEqual(len(original.events), len(restored.events))


if __name__ == "__main__":
    unittest.main()
