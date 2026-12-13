"""Opt-in reporting from a publisher-controlled daily export. No write credentials."""

import os, re, json
from datetime import datetime, timezone
from urllib.parse import urlsplit
from filelock import FileLock
from autonomous import save
from intelligence import channel_report
from execution_tools import fetch


def route(report):
    channels = report["channels"]
    clicks = sum(r["clicks"] for r in channels)
    orders = sum(r["approved_orders"] for r in channels)
    if clicks < 100:
        return (
            "Acquisition",
            "Check tracking and test one source of qualified traffic. Sample too small for a conversion decision.",
        )
    if not orders:
        return (
            "Conversion",
            "Check attribution delays and page-to-merchant fit. Propose one CTA test before changing the offer.",
        )
    return (
        "Analytics",
        "Compare net commission per click by channel, check reversals and propose one controlled test.",
    )


def sync(folder):
    with FileLock(str(folder / "feed.lock"), timeout=0):
        config = json.loads((folder / "feed.json").read_text())
        name = config["name"]
        if not re.fullmatch("[A-Z][A-Z0-9_]{0,40}", name):
            raise ValueError()
        base = "MARKETING_FEED_" + name
        url = os.environ[base + "_URL"]
        if urlsplit(url).hostname != config["host"]:
            raise ValueError()
        token = os.getenv(base + "_TOKEN")
        body = fetch(
            url,
            {
                "Accept": "text/csv",
                **({"Authorization": "Bearer " + token} if token else {}),
            },
        )
        if len(body.encode()) >= 1000000:
            raise ValueError()
        report = channel_report(body.encode())
        if not report["channels"]:
            raise ValueError()
        path = folder / "network.json"
        if path.exists() and json.loads(path.read_text())["end"] > report["end"]:
            raise ValueError()
        report.update(
            goal=config["goal"],
            program=config["program"],
            origin="Scheduled publisher export",
        )
        save(path, report)
        save(
            folder / "feed-status.json",
            dict(
                checked=datetime.now(timezone.utc).isoformat(), next_task=route(report)
            ),
        )
        return report


def enforce(profile, text):
    for term in profile.get("avoid", []):
        if term.casefold() in text.casefold():
            from workspace import NeedInput

            raise NeedInput(
                "Draft contains a prohibited brand phrase. Review your brand settings or retry."
            )
