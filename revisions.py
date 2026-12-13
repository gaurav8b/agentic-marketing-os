"""Feedback invalidates dependent drafts without altering the original project."""

STEPS = (
    "Programs",
    "Market",
    "Bing US",
    "Merchant terms",
    "Recommendation",
    "Performance review",
    "Website",
)


def fork(state, step, note, query=""):
    if step not in STEPS or not note.strip():
        raise ValueError()
    discard = {step, "Website"}
    if step not in ("Website", "Performance review"):
        discard.update(("Recommendation", "Performance review"))
    if step == "Programs":
        discard.update(("Merchant terms", "Bing US"))
    return dict(
        goal=state["goal"],
        status="paused",
        results={k: v for k, v in state["results"].items() if k not in discard},
        changes=[*state.get("changes", []), dict(step=step, note=note, query=query)],
    )


def summary(name, data):
    if name == "Recommendation":
        return data["report"]["reason"]
    if name == "Website":
        return (
            "Draft based on "
            + data["product"]
            + ". Review claims, search intent and channel fit before publishing."
        )
    if name == "Bing US":
        return (
            data.get("scope")
            or data.get("origin")
            or "Sampled query results only. Search volume remains unknown."
        )
    if name == "Performance review":
        return data
    return (
        str(len(data["pages"]))
        + " sources retrieved. "
        + {
            "Programs": "Candidate discovery only. Directories do not establish payouts.",
            "Market": "Review dates, geographic coverage and forecasts before relying on demand estimates.",
            "Merchant terms": "Merchant pages are checked for exact commission passages and conditions.",
        }[name]
    )
