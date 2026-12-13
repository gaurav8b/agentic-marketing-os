"""Opt-in local daily observations and weekly reviews, independent of browser sessions."""

from datetime import datetime, timedelta, timezone
import json, os, time
from pathlib import Path
import requests
from filelock import FileLock, Timeout
from autonomous import save
from execution_tools import fetch
from research import now

ROOT = Path(os.getenv("MARKETING_HOME", ".workbench"))


def stats(site, start, end, key, dimensions=None):
    if not key:
        raise PermissionError("Connect Plausible")
    query = dict(
        site_id=site.split("/")[2],
        metrics=["visitors", "pageviews", "bounce_rate"],
        date_range=[str(start), str(end)],
    )
    if dimensions:
        query.update(
            dimensions=dimensions,
            order_by=[["visitors", "desc"]],
            pagination={"limit": 10},
        )
    response = requests.post(
        "https://plausible.io/api/v2/query",
        json=query,
        headers={"Authorization": "Bearer " + key},
        timeout=25,
        allow_redirects=False,
    )
    response.raise_for_status()
    rows = response.json()["results"]
    if not rows and not dimensions:
        raise ValueError("Missing measurements")
    return [
        dict(
            zip(query["metrics"], row["metrics"], strict=True),
            group=row.get("dimensions", []),
        )
        for row in rows
    ]


def weekly(site, end, key):
    previous = stats(site, end - timedelta(days=13), end - timedelta(days=7), key)[0]
    current = stats(site, end - timedelta(days=6), end, key)[0]
    sources = stats(site, end - timedelta(days=6), end, key, ["visit:source"])
    change = current["visitors"] - previous["visitors"]
    if min(current["visitors"], previous["visitors"]) < 100:
        action = "Limited traffic. Collect more observations and check tracking before changing the offer."
    elif change < 0:
        action = "Investigate lost referrals and search visibility. Test one alternative acquisition channel."
    elif (
        current["bounce_rate"] is not None
        and previous["bounce_rate"] is not None
        and current["bounce_rate"] > previous["bounce_rate"]
    ):
        action = "Test a headline aligned with the leading source. Compare engagement before expanding."
    else:
        action = (
            "Test a clearer call to action and measure referral clicks before scaling."
        )
    return dict(
        previous=previous,
        current=current,
        visitor_change=change,
        sources=sources,
        suggested_test=action,
    )


def tick(folder, key, today=None):
    today = today or datetime.now(timezone.utc).date()
    day = today - timedelta(days=1)
    path = folder / "observations.json"
    with FileLock(str(path) + ".lock", timeout=0):
        release = json.loads((folder / "release.json").read_text())
        if (
            release["status"] != "verified"
            or not (folder / "enabled").exists()
            or (folder / "enabled").read_text() != release["version"]
        ):
            return
        site = release["site"]
        data = json.loads(path.read_text()) if path.exists() else {}
        entry = data.setdefault(str(day), {})
        if "metrics" not in entry:
            try:
                entry["reachable"] = bool(fetch(site))
            except Exception:
                entry["reachable"] = False
            entry["checked"] = now()
            save(path, data)
            entry["metrics"] = stats(site, day, day, key)[0]
            save(path, data)
        last = max((d for d, x in data.items() if "weekly" in x), default=None)
        if not last or last <= str(day - timedelta(days=7)):
            entry["weekly"] = weekly(site, day, key)
            save(path, data)
        return data


if __name__ == "__main__":
    while True:
        for flag in ROOT.glob("*/enabled"):
            try:
                tick(flag.parent, os.getenv("PLAUSIBLE_API_KEY"))
            except Timeout:
                pass
            except Exception:
                print(
                    flag.parent.name,
                    "Check analytics access or availability.",
                    flush=True,
                )
        from feedback import sync

        for flag in ROOT.glob("*/feed.json"):
            try:
                sync(flag.parent)
            except Timeout:
                pass
            except Exception:
                save(
                    flag.parent / "feed-status.json",
                    dict(
                        checked=now(),
                        error="Sales sync failed. Verify feed access and report format. Previous data retained.",
                    ),
                )
        from weekly import review

        for flag in ROOT.glob("*/weekly-enabled"):
            try:
                review(flag.parent)
            except Timeout:
                pass
            except Exception:
                print(flag.parent.name, "Weekly review paused.", flush=True)
        time.sleep(3600)
