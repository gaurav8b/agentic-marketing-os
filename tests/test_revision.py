import unittest, tempfile
from unittest.mock import patch, Mock
from pathlib import Path
from revisions import fork
from distribution import proposal, send, fingerprint
from autonomous import save
from workspace import execute


class RevisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.site = "https://test.example/"
        save(
            self.folder / "release.json",
            dict(version="v1", status="verified", site=self.site),
        )

    def test_fork(self):
        state = dict(goal="test", results=dict(Market=1, Recommendation=2, Website=3))
        self.assertEqual(
            fork(state, "Website", "new CTA")["results"],
            dict(Market=1, Recommendation=2),
        )
        self.assertEqual(fork(state, "Market", "new research")["results"], {})
        self.assertEqual(state["results"]["Website"], 3)

    def test_guided(self):
        jobs = {"a": ([], lambda _: 1), "b": (["a"], lambda d: d["a"] + 1)}
        first = execute(self.folder / "state", "test", jobs, guided=True)
        self.assertEqual(first["status"], "review")
        self.assertEqual(
            execute(self.folder / "state", "test", jobs, guided=True)["results"]["b"], 2
        )

    @patch("distribution.requests.post")
    def test_publication(self, post):
        post.return_value = Mock(status_code=201, headers={"x-restli-id": "test"})
        account = "urn:li:person:test"
        approval = fingerprint(
            "LinkedIn", "v1", proposal("LinkedIn", self.site, account, "copy")
        )

        def publish(copy):
            return send(
                self.folder,
                "LinkedIn",
                account,
                copy,
                "",
                "",
                "test",
                approval,
                "202606",
            )

        with self.assertRaises(PermissionError):
            publish("changed")
        self.assertEqual(publish("copy")["receipt"], "test")
        publish("copy")
        post.assert_called_once()

    @patch("distribution.requests.post", side_effect=TimeoutError)
    def test_no_uncertain_replay(self, post):
        image = "https://example.org/image.jpg"
        approval = fingerprint(
            "Pinterest",
            "v1",
            proposal("Pinterest", self.site, "42", "copy", image, "title"),
        )

        def publish():
            return send(
                self.folder, "Pinterest", "42", "copy", image, "title", "test", approval
            )

        with self.assertRaises(TimeoutError):
            publish()
        self.assertIn("Unconfirmed", publish()["status"])
        post.assert_called_once()
