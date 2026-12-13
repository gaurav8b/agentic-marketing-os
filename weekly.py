"""Opt-in seven-day review. Draft-only authority."""

import json, os
from datetime import date, datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from filelock import FileLock
from playbooks import GUIDES
from autonomous import save
from execution_tools import read_page
from evaluation import decode
from gateway import make_gateway


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def review(folder, ask=None, today=None):
    today = today or datetime.now(timezone.utc).date()
    marker = folder / "weekly-enabled"
    path = folder / "weekly.json"
    with FileLock(str(path) + ".lock", timeout=0):
        if not marker.exists():
            return
        last = load(path)
        if last and today < date.fromisoformat(last["date"]) + timedelta(
            days=7 if last["status"] == "reviewed" else 1
        ):
            return last
        record = dict(
            date=str(today),
            status="paused",
            reason="Check the worker model connection or saved evidence.",
        )
        save(path, record)
        if ask is None:
            key = os.getenv("OPENROUTER_API_KEY")
            if not key:
                return record
            ask = make_gateway("https://openrouter.ai/api/v1", "openrouter/free", key)
        results = load(folder / "state.json")["results"]
        offer = results["Recommendation"]["selected"]
        observations = load(folder / "observations.json")
        sales = load(folder / "network.json")
        recent = lambda s: 0 <= (today - date.fromisoformat(s)).days <= 7
        metrics = {d: v for d, v in observations.items() if recent(d)}
        if sales and (
            not recent(sales["end"]) or sales["program"] != offer["commission"]["url"]
        ):
            sales = {}
        current = read_page(offer["commission"]["url"])
        context = dict(
            offer=offer,
            terms_still_visible=all(
                offer[k]["quote"] in current["text"] for k in ("terms", "commission")
            ),
            page=results["Website"]["html"],
            channels=load(folder / "brief.json")["options"].get(
                "channels", "Organic only"
            ),
            recent_metrics=metrics,
            sales_snapshot=sales,
            previous_review=last.get("reviews", {}),
        )

        def judge(topic):
            task = (
                GUIDES[topic][2]
                + " Return JSON {decision: hold or test, reason: string, experiment: string}. Use available measurements only. Historical suggestions are unverified. No publishing or spending."
            )
            for _ in range(2):
                try:
                    answer = decode(ask(topic, task, json.dumps(context)))
                    if answer["decision"] in ("hold", "test") and all(
                        isinstance(answer[k], str) and answer[k].strip()
                        for k in ("reason", "experiment")
                    ):
                        return answer
                except (ValueError, TypeError, KeyError, AttributeError):
                    continue
            raise ValueError("Invalid review")

        topics = ["Offer", "Page", "Traffic"]
        with ThreadPoolExecutor(3) as pool:
            reviews = dict(zip(topics, pool.map(judge, topics)))
        draft = None
        if not context["terms_still_visible"]:
            reason = "Merchant terms changed or could not be matched. Recheck before revising."
        elif not sales and not any(x.get("metrics") for x in metrics.values()):
            reason = "No recent performance. Collect measurements before changing the campaign."
        elif not any(r["decision"] == "test" for r in reviews.values()):
            reason = "Hold current version."
        elif marker.exists():
            from affiliate_execution import campaign

            variant = folder / ("review-week-" + str(today))
            state = campaign(
                variant / "state.json",
                load(folder / "brief.json")["goal"],
                ask,
                key="",
                weekly_reviews=reviews,
                **load(folder / "brief.json")["options"]
            )
            draft = state["status"] == "ready"
            reason = (
                "New draft ready for review."
                if draft
                else "Draft paused. Check the weekly evidence."
            )
        else:
            return
        record = dict(
            date=str(today),
            status="reviewed",
            reason=reason,
            reviews=reviews,
            draft=draft,
        )
        save(folder / ("review-week-" + str(today)) / "review.json", record)
        save(path, record)
        return record
