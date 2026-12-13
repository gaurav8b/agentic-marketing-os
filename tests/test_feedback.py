import tempfile, json, os, unittest
from pathlib import Path
from unittest.mock import patch
from feedback import sync, route, enforce
from workspace import NeedInput


class ResponseTests(unittest.TestCase):
    def test_routing(self):
        for clicks, orders, expected in [
            (2, 0, "Acquisition"),
            (105, 0, "Conversion"),
            (110, 3, "Analytics"),
        ]:
            self.assertEqual(
                route(dict(channels=[dict(clicks=clicks, approved_orders=orders)]))[0],
                expected,
            )

    def test_rules(self):
        with self.assertRaises(NeedInput):
            enforce(dict(avoid=["guaranteed"]), "GUARANTEED")

    def test_sync(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(
            os.environ, MARKETING_FEED_TEST_URL="https://feed.example/report"
        ), patch("feedback.fetch") as read:
            folder = Path(d)
            (folder / "feed.json").write_text(
                json.dumps(
                    dict(
                        name="TEST",
                        goal="Books",
                        program="merchant",
                        host="feed.example",
                    )
                )
            )
            read.return_value = (
                "date,channel,clicks,approved_orders,net_usd\n2025-01-01,blog,15,1,3.50"
            )
            self.assertEqual(sync(folder), sync(folder))
            before = (folder / "network.json").read_bytes()
            read.return_value = "invalid"
            with self.assertRaises(ValueError):
                sync(folder)
            self.assertEqual(before, (folder / "network.json").read_bytes())
