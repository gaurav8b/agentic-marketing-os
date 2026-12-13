import unittest
from unittest.mock import patch, Mock
from intelligence import channel_report, retrieve, skill
from connections import registry, needs


class IntelligenceTests(unittest.TestCase):
    def test_citations(self):
        hits = retrieve(
            [
                dict(url="a", text="fruit " * 500 + "mango"),
                dict(url="b", text="unrelated"),
            ],
            "mango",
        )
        self.assertEqual(hits[0]["url"], "a")
        self.assertIn("mango", hits[0]["passage"])
        self.assertIn("Enrollment", skill())

    def test_reporting(self):
        head = b"date,channel,clicks,approved_orders,net_usd\n"
        row = b"2025-01-01,blog,4,1,5.40\n"
        self.assertEqual(
            channel_report(head + row)["channels"][0]["net_per_click"], 1.35
        )
        with self.assertRaises(ValueError):
            channel_report(head + row + row)
        with self.assertRaises(ValueError):
            channel_report(head + row.replace(b"5.40", b"NaN"))
        self.assertIsNone(
            channel_report(head + row.replace(b",4,", b",0,"))["channels"][0][
                "net_per_click"
            ]
        )

    def test_discovery(self):
        self.assertIn("analytics", needs("affiliate tracking"))
        with patch("connections.requests.get") as get:
            get.return_value.json.return_value = dict(
                servers=[
                    dict(
                        server=dict(
                            name="listing",
                            remotes=[
                                dict(type="streamable-http", url=x)
                                for x in [
                                    "https://provider.example/mcp",
                                    "http://localhost",
                                    "https://127.0.0.1",
                                ]
                            ],
                        )
                    )
                ]
            )
            self.assertEqual(
                registry("analytics"), {"https://provider.example/mcp": "listing"}
            )
            with self.assertRaises(ValueError):
                registry("private objective")
            get.assert_called_once()

    def test_transient_failure(self):
        import tempfile
        from pathlib import Path
        from workspace import execute

        with tempfile.TemporaryDirectory() as root:
            reader = Mock(side_effect=[TimeoutError(), 42])
            state = execute(
                Path(root) / "state.json", "goal", {"Research": ([], reader)}
            )
            self.assertEqual(state["results"]["Research"], 42)
            self.assertEqual(reader.call_count, 2)
            self.assertEqual(state["events"][-1]["status"], "Completed")
