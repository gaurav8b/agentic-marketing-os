"""Offline smoke tests; no API keys or paid calls required."""

import unittest
from engine import run, validate


class EngineTests(unittest.TestCase):
    def test_mock(self):
        outputs = list(run("Affiliate campaign", lambda *args: "SIMULATED", True))
        self.assertEqual(outputs[0][0], "Plan")
        self.assertEqual(outputs[-2][0], "Supervisor")
        self.assertTrue(any(role == "seo" for role, _ in outputs))

    def test_bad_dependency(self):
        with self.assertRaises(ValueError):
            validate([{"id": "1", "agent": "seo", "task": "test", "depends_on": ["2"]}])

    def test_unknown_agent(self):
        with self.assertRaises(ValueError):
            validate([{"id": "1", "agent": "unknown", "task": "test"}])


if __name__ == "__main__":
    unittest.main()
