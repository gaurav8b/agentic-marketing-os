import unittest, tempfile, json
from pathlib import Path
from learning import recall, strategy, MODES
from streamlit.testing.v1 import AppTest
from unittest.mock import patch


class LearningTests(unittest.TestCase):
    def test_measurements(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "first"
            folder.mkdir()
            (folder / "brief.json").write_text(
                json.dumps(dict(goal="Books", options={}))
            )
            (folder / "observations.json").write_text(
                json.dumps(
                    {
                        "2026-01-01": {
                            "metrics": {"visitors": 0},
                            "weekly": {"visitor_change": -3},
                        }
                    }
                )
            )
            self.assertEqual(recall(d, "music"), [])
            history = recall(d, "books")
            self.assertEqual(
                strategy(MODES[0], "idea", history, 500)["measured_history"][0][
                    "weekly"
                ]["visitor_change"],
                -3,
            )

    def test_settings(self):
        with tempfile.TemporaryDirectory() as d, patch("monitor.ROOT", Path(d)):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15
            ).run()
            self.assertEqual(app.selectbox(key="channels").value, "Organic only")
            app.selectbox(key="channels").select("Paid only").run()
            self.assertFalse(app.exception)
            self.assertTrue(any("planning only" in x.value for x in app.info))
