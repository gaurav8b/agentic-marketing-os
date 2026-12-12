"""Read-only tools; no publishing, spending or arbitrary URL fetching."""
import json
import os
from urllib.request import Request, urlopen

def search_web(query):
    # Optional Brave Search API; fixed endpoint avoids arbitrary network destinations.
    key = os.getenv("BRAVE_SEARCH_API_KEY")
    if not key:
        return {"status":"unavailable","reason":"BRAVE_SEARCH_API_KEY not configured"}
    from urllib.parse import urlencode
    url = "https://api.search.brave.com/res/v1/web/search?" + urlencode({"q":query[:400],"count":5})
    request = Request(url, headers={"X-Subscription-Token":key,"Accept":"application/json"})
    with urlopen(request, timeout=15) as response:
        data = json.load(response)
    return {"status":"ok","sources":[{"title":x.get("title"),"url":x.get("url"),"snippet":x.get("description")} for x in data.get("web",{}).get("results",[])]}

def campaign_math(clicks, conversion_rate, commission, cost):
    # All inputs are assumptions, not measured campaign results.
    revenue = clicks * conversion_rate * commission
    return {"estimated_revenue":revenue,"estimated_profit":revenue-cost}

def research_context(agent, objective, task, mock):
    if mock or agent not in {"research","seo","traffic"}:
        return {"status":"not_run"}
    try:
        return search_web(objective + " " + task)
    except Exception as exc:
        return {"status":"unavailable","reason":type(exc).__name__}
