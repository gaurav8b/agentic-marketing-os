from research import lookup as search_web


def campaign_math(clicks, conversion_rate, commission, cost):
    # All inputs are assumptions, not measured campaign results.
    revenue = clicks * conversion_rate * commission
    return {"estimated_revenue": revenue, "estimated_profit": revenue - cost}


def research_context(agent, objective, task, mock):
    if mock or agent not in {"research", "seo", "traffic"}:
        return {"status": "not_run"}
    try:
        return search_web(objective + " " + task)
    except Exception as exc:
        return {"status": "unavailable", "reason": type(exc).__name__}
