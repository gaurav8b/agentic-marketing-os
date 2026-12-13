"""Retrieve recent measured outcomes for the same objective across saved projects."""

import json
from pathlib import Path

MODES = ("Organic only", "Organic and paid", "Paid only")


def recall(root, goal):
    reports = []
    for path in Path(root).glob("*/observations.json"):
        try:
            brief = json.loads(path.with_name("brief.json").read_text())
            if brief["goal"].strip().casefold() != goal.strip().casefold():
                continue
            observations = json.loads(path.read_text())
            for date, row in observations.items():
                if row.get("weekly") and row.get("metrics"):
                    reports.append(
                        dict(
                            through=date,
                            weekly=row["weekly"],
                            previous_strategy=brief["options"].get(
                                "channels", MODES[0]
                            ),
                        )
                    )
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return sorted(reports, key=lambda r: r["through"], reverse=True)[:3]


def strategy(channels, angle, reports, target):
    if channels not in MODES:
        raise ValueError("Unknown acquisition mode")
    return dict(
        traffic=channels,
        marketer_insight=angle
        or "Identify an audience and acquisition hypothesis independently.",
        monthly_commission_goal_usd=target or None,
        measured_history=reports,
        constraints="Treat insights as hypotheses. Explain adoption or rejection. Check merchant restrictions before recommending brand domains. No purchase, ad activation or publishing. Never predict ranking. Separate verified outcomes from suggestions. Visits alone cannot establish purchases or revenue.",
    )
