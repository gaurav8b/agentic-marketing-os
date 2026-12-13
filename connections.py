"""Public registry discovery without transmitting campaign text or credentials."""

from urllib.parse import urlsplit
import requests
from landing_workflow import public_link


def needs(goal):
    categories = {
        "analytics": (
            "conversion",
            "tracking",
            "analytics",
            "affiliate",
            "performance",
        ),
        "search": ("bing", "seo", "traffic", "search", "research"),
        "social": ("instagram", "social", "pinterest"),
    }
    return [k for k, v in categories.items() if any(x in goal.lower() for x in v)] or [
        "search"
    ]


def registry(category):
    if category not in ("analytics", "search", "social"):
        raise ValueError()
    response = requests.get(
        "https://registry.modelcontextprotocol.io/v0.1/servers",
        params={"search": category, "limit": 20, "version": "latest"},
        timeout=10,
    )
    response.raise_for_status()
    result = {}
    for entry in response.json()["servers"]:
        server = entry["server"]
        for remote in server.get("remotes", []):
            if remote.get("type") != "streamable-http":
                continue
            try:
                url = public_link(remote["url"])
            except (KeyError, ValueError):
                continue
            if urlsplit(url).query or "{" in url:
                continue
            result[url] = server["name"]
    return result
