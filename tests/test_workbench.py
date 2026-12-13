"""All product data, service responses and metrics here are synthetic test fixtures."""

import json, os, tempfile, unittest
from datetime import date
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock, patch, AsyncMock
from affiliate_execution import campaign, verify
from autonomous import run as act
from engine import run
from evaluation import evaluate, CRITERIA
from mcp_gateway import ResearchGateway
from monitor import tick, weekly
from publishing import publish, digest, package, host
from research import bing, lookup
from workspace import execute, NeedInput

PASS = json.dumps(dict(scores=dict.fromkeys(CRITERIA, 2), defects=[]))
URL = "https://fixture.example/terms"
RATE = "Test partners receive 10% per eligible sale."
TERMS = "Test applications require approval."
CITE = {"quote": TERMS, "url": URL, "analysis": "fixture"}
REPORT = dict(
    offers=[dict(name="Test", commission=dict(url=URL, quote=RATE), terms=CITE)],
    winner=0,
    reason="fixture",
    limitations="fixture",
    bing_analysis="fixture",
    demand=CITE,
    growth=CITE,
    competition=CITE,
)
PAGES = dict(pages=[dict(url=URL, text=RATE + TERMS + " Test market growth.")])


def ask(role, *args):
    if role == "Offer selection":
        return json.dumps(REPORT)
    if role == "Evaluator":
        return PASS
    if role == "Landing page":
        return json.dumps(
            dict(
                title="Title",
                headline="<script>",
                description="D",
                introduction="Intro",
                benefits=["One"],
            )
        )
    return "fixture"


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "state.json"

    def test_brand_fallback_requires_independent_mentions_and_topic(self):
        from affiliate_execution import brand_search

        pages = [
            dict(
                url="https://" + domain + "/list",
                text="1. ABC products 2. XYZ products",
            )
            for domain in ("one.example", "two.example")
        ]
        with patch(
            "affiliate_execution.bing",
            return_value=dict(sources=[dict(title="Unrelated games")]),
        ) as search:
            with self.assertRaises(NeedInput):
                brand_search("Books", dict(pages=pages[:1]))
            search.assert_not_called()
            with self.assertRaises(NeedInput):
                brand_search("Books", dict(pages=pages))
            search.return_value = dict(
                sources=[dict(title="ABC Books"), dict(title="Games")]
            )
            result = brand_search("Books", dict(pages=pages))
            self.assertIn("brand", result["scope"])
            self.assertEqual(len(result["samples"][0]["sources"]), 1)

    def test_directory_leads_to_merchant_page(self):
        from affiliate_execution import merchant_pages

        pages = [
            dict(url="https://" + domain + "/list", text="1. Example Store reviews")
            for domain in ("one.example", "two.example")
        ]
        merchant = "https://www.examplestore.example/affiliates"
        with patch(
            "affiliate_execution.lookup",
            return_value={"sources": [{"url": URL}, {"url": merchant}]},
        ), patch(
            "affiliate_execution.read_page", return_value=dict(url=merchant, text="Commission " + RATE)
        ) as read:
            found = merchant_pages(dict(pages=pages), None)
            self.assertEqual(found["pages"][0]["url"], merchant)
            read.assert_called_once_with(merchant)

    def test_market_retry(self):
        from affiliate_execution import market_reports

        with patch(
            "affiliate_execution.collect",
            side_effect=[dict(pages=[dict(text="unrelated market growth")]), PAGES],
        ) as search:
            self.assertEqual(market_reports("Test", None), PAGES)
            self.assertEqual(search.call_count, 2)

    def test_recovery_reuses_completed_work(self):
        first = Mock(return_value=7)

        def failed(_):
            raise NeedInput("unavailable")

        jobs = {"a": ([], first), "b": ([], failed), "c": (["b"], lambda d: d["b"] + 1)}
        state = execute(
            self.path, "goal", jobs, recovery={"b": (["a"], lambda d: d["a"])}
        )
        self.assertEqual(state["errors"], {})
        self.assertEqual(state["results"]["c"], 8)
        execute(self.path, "goal", jobs)
        first.assert_called_once()

    def test_rubric_repair(self):
        model = Mock(side_effect=["{}", PASS])
        self.assertTrue(evaluate(model, "", "", "", {})["passed"])
        self.assertEqual(model.call_count, 2)
        self.assertIsNone(
            evaluate(Mock(return_value=PASS.replace("2", "true")), "", "", "", {})[
                "scores"
            ]
        )

    def test_revision_and_checkpoint(self):
        answers = iter(
            [
                '[{"agent":"content","task":"Write","id":"a"}]',
                "bad",
                PASS.replace("2", "1"),
                "good",
                PASS,
                "summary",
                PASS,
            ]
        )
        state = {}
        list(run("goal", lambda *a: next(answers), persist=state.update))
        self.assertEqual(state["results"]["a"], "good")
        self.assertEqual(state["assessments"]["a"]["scores"]["evidence"], 2)
        self.assertTrue(state["assessments"]["Supervisor"]["passed"])

    def test_graph_concurrency_and_recovery(self):
        barrier = Barrier(2, timeout=3)
        jobs = {x: ([], lambda _: barrier.wait()) for x in ("a", "b")}
        jobs["c"] = (["a", "b"], lambda _: 1 / 0)
        self.assertEqual(execute(self.path, "g", jobs)["status"], "paused")
        jobs["c"] = (["a", "b"], lambda d: sum(d.values()))
        self.assertEqual(execute(self.path, "g", jobs)["results"]["c"], 1)
        with self.assertRaises(ValueError):
            execute(self.path, "another", jobs)

    @patch(
        "affiliate_execution.read_page",
        return_value=dict(url=URL, text="fixture " * 30),
    )
    @patch("affiliate_execution.search_market", return_value={"samples": ["fixture"]})
    @patch("affiliate_execution.collect", return_value=PAGES)
    def test_launch_resume_and_approval(self, collect, market, read):
        first = campaign(self.path, "test", None)
        self.assertEqual(first["status"], "paused")
        self.assertNotIn("Website", first["results"])
        second = campaign(self.path, "test", ask)
        self.assertEqual(collect.call_count, 2)
        asset = second["results"]["Website"]
        self.assertTrue(asset["preview_only"])
        self.assertIn("&lt;script&gt;", asset["html"])
        files = package(
            asset, "https://go.example/?a=b&b=c", host("fixture"), index=True
        )
        self.assertIn("a=b&amp;b=c", files["index.html"])
        self.assertIn("canonical", files["index.html"])
        version = digest(files, "fixture")
        with self.assertRaises(PermissionError):
            publish(self.folder, files, "other", version)
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(NeedInput):
            publish(self.folder, files, "fixture", version)
        with patch("publishing.shutil.which", return_value="cli"), patch(
            "publishing.deploy_cloudflare"
        ) as deploy, patch(
            "publishing.fetch",
            side_effect=["old", files["index.html"], list(files.values())[-1]],
        ), patch(
            "publishing.requests.get", return_value=Mock(status_code=202)
        ):
            with self.assertRaises(NeedInput):
                publish(
                    self.folder,
                    files,
                    "fixture",
                    version,
                    dict(
                        CLOUDFLARE_ACCOUNT_ID="fixture", CLOUDFLARE_API_TOKEN="fixture"
                    ),
                )
            receipt = publish(self.folder, files, "fixture", None)
            self.assertEqual(receipt["indexnow"], 202)
            self.assertEqual(deploy.call_count, 1)

    def test_unsubstantiated_commission(self):
        with self.assertRaises(ValueError):
            verify(
                REPORT,
                dict(Programs=dict(pages=[dict(url=URL, text=TERMS)]), Market=PAGES),
            )

    @patch("research.fetch")
    def test_wrong_market_and_irrelevant_results(self, fetch):
        fetch.return_value = 'Region:"IN" Mkt:"en-US" <li class="b_algo"><h2><a href="https://example.org">Other</a></h2></li>'
        with self.assertRaises(ValueError):
            bing("Other")
        fetch.return_value = fetch.return_value.replace("IN", "US")
        with self.assertRaises(ValueError):
            bing("Test")
        self.assertEqual(bing("Other")["sources"][0]["position"], 1)

    @patch("research.fetch", side_effect=TimeoutError)
    @patch("ddgs.DDGS")
    def test_search_fallback(self, ddgs, fetch):
        ddgs.return_value.text.return_value = [dict(title="test", href=URL)]
        self.assertEqual(lookup("test", "fixture")["provider"], "DDGS")

    @patch("monitor.fetch", return_value="live")
    @patch(
        "monitor.stats", return_value=[dict(visitors=1, pageviews=1, bounce_rate=None)]
    )
    def test_daily_idempotency(self, stats, fetch):
        (self.folder / "release.json").write_text(
            json.dumps(dict(version="a", site=URL, status="verified"))
        )
        self.assertIsNone(tick(self.folder, "key"))
        (self.folder / "enabled").write_text("a")
        for _ in range(2):
            data = tick(self.folder, "key", date(2026, 12, 10))
        self.assertEqual(stats.call_count, 4)
        self.assertIn("Limited traffic", data["2026-12-09"]["weekly"]["suggested_test"])


class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_auth_failure_and_alternative(self):
        gateway = ResearchGateway(
            {
                "tools": dict(
                    url="https://fixture.example",
                    token_env="FIXTURE_TOKEN",
                    read_only_tools=["a", "b"],
                )
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state"
            first = await act("test", ask, gateway, path, graded=True)
            self.assertEqual(first["status"], "authentication_required")
            gateway._request = AsyncMock(
                side_effect=[
                    dict(status="ok", tools=[dict(name=x) for x in "abc"]),
                    dict(status="error"),
                    dict(status="ok", result="fixture"),
                ]
            )
            decisions = [
                dict(action="call", server="tools", tool=x, arguments={}) for x in "ab"
            ] + [dict(action="finish", summary="fixture")]
            model = Mock(side_effect=[json.dumps(d) for d in decisions] + [PASS])
            state = await act("test", model, gateway, path, graded=True)
            self.assertEqual(state["status"], "complete")
            self.assertTrue(state["review"]["passed"])
            self.assertEqual(
                (await gateway.invoke("tools", "c", {}, approved=True))["status"],
                "approval_required",
            )

    async def test_sdk_discovery_and_invocation(self):
        from mcp.server.fastmcp import FastMCP
        from mcp.shared.memory import create_client_server_memory_streams
        from contextlib import asynccontextmanager
        import anyio

        server = FastMCP("test")

        @server.tool()
        def echo(term: str) -> str:
            return term

        @asynccontextmanager
        async def transport(*args, **kwargs):
            async with create_client_server_memory_streams() as (
                client,
                backend,
            ), anyio.create_task_group() as group:
                group.start_soon(
                    server._mcp_server.run,
                    *backend,
                    server._mcp_server.create_initialization_options()
                )
                try:
                    yield (*client, None)
                finally:
                    group.cancel_scope.cancel()

        with patch("mcp_gateway.streamablehttp_client", transport):
            g = ResearchGateway({"test": dict(url=URL, read_only_tools=["echo"])})
            tools = (await g.discover())["test"]["tools"]
            self.assertEqual(tools[0]["name"], "echo")
            result = await g.invoke("test", "echo", dict(term="test-query"))
            self.assertEqual(result["result"]["content"][0]["text"], "test-query")


class UITests(unittest.TestCase):
    def test_practice(self):
        from streamlit.testing.v1 import AppTest

        with tempfile.TemporaryDirectory() as root, patch.dict(
            os.environ, {"MARKETING_HOME": root}
        ):
            with patch("monitor.ROOT", Path(root)):
                app = AppTest.from_file(
                    str(Path(__file__).resolve().parents[1] / "app.py"),
                    default_timeout=15,
                ).run()
                app.radio[0].set_value("Practice").run()
                next(i for i in app.text_input if i.label.startswith("What")).set_value(
                    "Draft a newsletter"
                ).run()
                next(i for i in app.button if i.label == "Start").click().run()
                self.assertFalse(app.exception)
                self.assertTrue(any("SIMULATED" in x.value for x in app.markdown))
