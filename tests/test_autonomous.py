import json
import tempfile
import unittest
from pathlib import Path
from autonomous import run

class Gateway:
    def __init__(self, status="ok"):
        self.status = status
        self.calls = []
    async def discover(self):
        return {"test": {"status": self.status, "tools": [{"name": "read"}] if self.status == "ok" else []}}
    async def invoke(self, server, tool, arguments, *, approved=False):
        self.calls.append(approved)
        return {"status": "ok", "result": "fixture evidence"} if approved else {"status": "approval_required"}

ACTION = {"action": "call", "server": "test", "tool": "read", "arguments": {}}
def ask(role, skill, prompt):
    if role == "Evaluator":
        return '{"passed": true}'
    return json.dumps({"action": "finish", "summary": "fixture"} if json.loads(prompt)["history"] else ACTION)

class OrchestrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "state.json"

    async def test_approval_and_resume(self):
        gateway = Gateway()
        state = await run("goal", ask, gateway, self.path)
        self.assertEqual(state["status"], "approval_required")
        state = await run("goal", ask, gateway, self.path, approval=ACTION)
        self.assertEqual(state["status"], "complete")
        self.assertEqual(gateway.calls, [False, True])
        await run("goal", ask, gateway, self.path)
        self.assertEqual(gateway.calls, [False, True])

    async def test_missing_tools(self):
        state = await run("goal", ask, Gateway("error"), self.path)
        self.assertEqual(state["status"], "tools_unavailable")

    async def test_missing_authentication(self):
        state = await run("goal", ask, Gateway("authentication_required"), self.path)
        self.assertEqual(state["status"], "authentication_required")

    async def test_uncertain_execution_never_replays(self):
        self.path.write_text(json.dumps({"objective": "goal", "history": [], "status": "running", "pending": ACTION}))
        gateway = Gateway()
        state = await run("goal", ask, gateway, self.path)
        self.assertEqual(state["status"], "uncertain_execution")
        self.assertEqual(gateway.calls, [])

if __name__ == "__main__":
    unittest.main()
