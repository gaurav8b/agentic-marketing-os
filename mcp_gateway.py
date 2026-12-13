"""MCP transport for operator-configured trusted servers."""

import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


class MCPGateway:
    def __init__(self, servers, credentials=None):
        self.credentials = credentials or {}
        self.servers = dict(servers)

    async def _request(self, server, tool=None, arguments=None):
        config = self.servers[server]
        url = config["url"]
        if not url.startswith("https://"):
            raise ValueError("MCP servers must use HTTPS")
        headers = {}
        token_env = config.get("token_env")
        if token_env:
            token = self.credentials.get(server) or os.environ.get(token_env)
            if not token:
                return {
                    "status": "authentication_required",
                    "server": server,
                    "credential": token_env,
                }
            headers["Authorization"] = "Bearer " + token
        async with asyncio.timeout(60):
            async with streamablehttp_client(url, headers=headers) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    if tool is None:
                        tools = []
                        cursor = None
                        while True:
                            page = await session.list_tools(cursor=cursor)
                            tools.extend(t.model_dump(mode="json") for t in page.tools)
                            cursor = page.nextCursor
                            if not cursor:
                                break
                        return {"status": "ok", "tools": tools}
                    result = await session.call_tool(tool, arguments or {})
                    return {
                        "status": "error" if result.isError else "ok",
                        "result": result.model_dump(mode="json"),
                    }

    async def discover(self):
        async def one(name):
            try:
                return name, await self._request(name)
            except Exception as exc:
                return name, failure(exc)

        return dict(await asyncio.gather(*(one(name) for name in self.servers)))

    async def invoke(self, server, tool, arguments, *, approved=False):
        # Never trust remote annotations alone to authorize side effects.
        if tool not in self.servers[server].get("read_only_tools", []) and not approved:
            return {"status": "approval_required", "server": server, "tool": tool}
        try:
            return await self._request(server, tool, arguments)
        except Exception as exc:
            return failure(exc)


def failure(exc):
    if isinstance(exc, BaseExceptionGroup):
        if any(
            failure(x)["status"] == "authentication_required" for x in exc.exceptions
        ):
            return {"status": "authentication_required"}
    if getattr(getattr(exc, "response", None), "status_code", None) in (401, 403):
        return {"status": "authentication_required"}
    return {"status": "error", "error_type": type(exc).__name__}


class ResearchGateway(MCPGateway):
    """Only operator-approved free reads are available to autonomous specialists."""

    async def discover(self):
        catalog = await super().discover()
        for server, entry in catalog.items():
            entry["tools"] = [
                t
                for t in entry.get("tools", [])
                if t["name"] in self.servers[server].get("read_only_tools", [])
            ]
        return catalog

    async def invoke(self, server, tool, arguments, *, approved=False):
        return await super().invoke(server, tool, arguments, approved=False)
