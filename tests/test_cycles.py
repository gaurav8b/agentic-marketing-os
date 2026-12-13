import json, unittest, tempfile
from unittest.mock import patch, Mock
from pathlib import Path
from datetime import date
from autonomous import save
from weekly import review
from digital import studio, validate_market
from evaluation import CRITERIA


class CycleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.day = date(2026, 1, 2)
        self.cite = dict(url="https://a.example", quote="A specific audience problem")
        self.price = dict(url="https://b.example", quote="Comparable workbook USD 18")
        self.report = dict(
            concept="Test guide",
            problem=self.cite,
            competitor=self.price,
            rationale="test",
            validation_test="test",
            test_price_usd=15,
        )
        self.model = Mock(
            return_value=json.dumps(
                dict(decision="test", reason="test", experiment="test")
            )
        )
        save(
            self.folder / "state.json",
            dict(
                results={
                    "Recommendation": {
                        "selected": {"terms": self.cite, "commission": self.cite}
                    },
                    "Website": {"html": "fixture"},
                }
            ),
        )
        save(self.folder / "brief.json", dict(goal="fixture", options={}))

    @patch("weekly.read_page", return_value={"text": "A specific audience problem"})
    def test_cadence(self, read):
        self.assertIsNone(review(self.folder, self.model, self.day))
        (self.folder / "weekly-enabled").touch()
        result = review(self.folder, self.model, self.day)
        self.assertFalse(result["draft"])
        review(self.folder, self.model, date(2026, 1, 8))
        self.assertEqual(self.model.call_count, 3)
        review(self.folder, self.model, date(2026, 1, 9))
        self.assertEqual(self.model.call_count, 6)

    @patch("weekly.read_page", return_value={"text": "A specific audience problem"})
    @patch("affiliate_execution.campaign", return_value={"status": "ready"})
    def test_private_revision(self, run, read):
        (self.folder / "weekly-enabled").touch()
        save(
            self.folder / "observations.json",
            {"2026-01-01": {"metrics": {"visitors": 20}}},
        )
        self.assertTrue(review(self.folder, self.model, self.day)["draft"])
        self.assertNotEqual(run.call_args.args[0], self.folder / "state.json")
        self.assertFalse((self.folder / "release.json").exists())

    def test_no_price(self):
        with self.assertRaises(ValueError):
            validate_market(
                self.report,
                {self.cite["url"]: self.cite["quote"], self.price["url"]: "unrelated"},
            )

    @patch("digital.collect")
    def test_bundle(self, collect):
        collect.return_value = dict(
            pages=[dict(url=r["url"], text=r["quote"]) for r in (self.cite, self.price)]
        )

        def model(role, *args):
            if role == "Evaluator":
                return json.dumps(dict(scores=dict.fromkeys(CRITERIA, 2), defects=[]))
            if role == "Product research":
                return json.dumps(self.report)
            return "Test fixture <script>"

        result = studio(self.folder / "product.json", "fixture", model)
        files = result["results"]["Product"]
        self.assertIn("workbook.md", files)
        self.assertNotIn("<script>", files["index.html"])
        self.assertIn("noindex", files["index.html"])
