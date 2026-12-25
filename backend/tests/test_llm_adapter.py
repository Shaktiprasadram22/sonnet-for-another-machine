import os
import unittest
from unittest.mock import patch

import httpx

from app.llm_adapter import OpenRouterArtifactGenerator, generator_from_env
from app.simulation import simulate


def _mock_client(content: str) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-key"
        return httpx.Response(200, json={
            "choices": [{"message": {"content": content}}]})
    return httpx.Client(transport=httpx.MockTransport(handler))


class LlmAdapterTests(unittest.TestCase):
    def test_generator_parses_response(self):
        gen = OpenRouterArtifactGenerator(
            "test-key", client=_mock_client('"a sonnet about schedulers."'))
        self.assertEqual(gen("Volta", "kernel engineer"),
                         "a sonnet about schedulers")

    def test_no_key_no_generator(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(generator_from_env())

    def test_llm_artifacts_used_in_simulation(self):
        gen = OpenRouterArtifactGenerator(
            "test-key", client=_mock_client("a duet for two compilers"))
        sim = simulate("encouraged", "permissive", seed=7,
                       artifact_generator=gen)
        self.assertIn("a duet for two compilers", sim.artifacts)

    def test_llm_failure_falls_back_to_templates(self):
        def broken(name, role):
            raise RuntimeError("network down")
        sim = simulate("encouraged", "permissive", seed=7,
                       artifact_generator=broken)
        self.assertTrue(sim.artifacts)  # templates filled in


if __name__ == "__main__":
    unittest.main()
