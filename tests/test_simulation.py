import unittest

from sonnet_agents import Guardrails, simulate


class ScenarioTests(unittest.TestCase):
    def test_deterministic_for_a_seed(self):
        a = simulate("encouraged", seed=5).summary()
        b = simulate("encouraged", seed=5).summary()
        self.assertEqual(a, b)

    def test_unknown_scenario_rejected(self):
        with self.assertRaises(ValueError):
            simulate("agents-on-holiday")

    def test_encouragement_increases_drift(self):
        focused = simulate("focused", seed=7)
        encouraged = simulate("encouraged", seed=7)
        self.assertGreater(encouraged.drift, focused.drift)
        self.assertGreater(len(encouraged.artifacts), 0)

    def test_focused_team_finishes_more_task(self):
        focused = simulate("focused", seed=7)
        encouraged = simulate("encouraged", seed=7,
                              guardrails=Guardrails(enabled=False))
        self.assertGreaterEqual(focused.task_progress,
                                encouraged.task_progress)


class GuardrailTests(unittest.TestCase):
    def test_creative_budget_caps_off_task_actions(self):
        rails = Guardrails(enabled=True, creative_budget=10,
                           drift_threshold=1.0)  # budget only, no redirect
        report = simulate("open-ended", seed=7, guardrails=rails)
        off_task = report.counts.get("creative", 0) + report.counts.get("social", 0)
        self.assertLessEqual(off_task, 10)

    def test_drift_review_intervenes(self):
        rails = Guardrails(enabled=True, drift_threshold=0.2,
                           creative_budget=10_000)
        report = simulate("encouraged", seed=7, guardrails=rails)
        self.assertTrue(report.interventions)

    def test_no_guardrails_no_interventions(self):
        report = simulate("encouraged", seed=7,
                          guardrails=Guardrails(enabled=False))
        self.assertEqual(report.interventions, [])

    def test_tool_allowlist_refuses_outside_tools(self):
        report = simulate("open-ended", rounds=80, seed=3)
        for line in report.blocked_tools:
            self.assertIn("refused", line)


if __name__ == "__main__":
    unittest.main()
