"""Public, read-only discovery. Search results are leads, never proof of terms."""

from base64 import urlsafe_b64decode
from datetime import datetime, timezone
import json, os, re
from urllib.parse import parse_qs, urlencode, urlsplit
from bs4 import BeautifulSoup
from execution_tools import fetch


def now():
    return datetime.now(timezone.utc).isoformat()


def bing(query, us=True):
    url = (
        "https://www.bing.com/search?"
        + urlencode(dict(q=query[:350]))
        + ("&cc=US&setlang=en-US" if us else "")
    )
    body = fetch(
        url, {"User-Agent": "MarketingWorkbench/1.0", "Accept-Language": "en-US"}
    )
    if us and not all(s in body for s in ('Region:"US"', 'Mkt:"en-US"')):
        raise ValueError("US search location unconfirmed")
    rows = []
    for a in BeautifulSoup(body, "html.parser").select("li.b_algo h2 a[href]"):
        link = a["href"]
        if urlsplit(link).hostname == "www.bing.com":
            token = parse_qs(urlsplit(link).query).get("u", [""])[0]
            if not token.startswith("a1"):
                continue
            try:
                link = urlsafe_b64decode(token[2:] + "===").decode()
            except ValueError:
                continue
        if link.startswith("https://"):
            rows.append(
                dict(
                    title=a.get_text(" ", strip=True), url=link, position=len(rows) + 1
                )
            )
    terms = set(re.findall(r"\w+", query.lower())) - {
        "best",
        "for",
        "the",
        "in",
        "and",
        "of",
        "us",
    }
    rows = [
        r
        for r in rows
        if len(terms.intersection(re.findall(r"\w+", r["title"].lower())))
        >= min(2, len(terms))
    ]
    if not rows:
        raise ValueError("No readable organic search results")
    return dict(
        provider="Bing US" if us else "Bing (regional)",
        query=query,
        source=url,
        observed=now(),
        sources=rows[:10],
    )


def lookup(query, key=None):
    if key is None:
        key = os.getenv("BRAVE_SEARCH_API_KEY")
    providers = []
    if key:
        try:
            url = "https://api.search.brave.com/res/v1/web/search?" + urlencode(
                {"q": query[:350], "count": 8, "country": "US"}
            )
            data = json.loads(
                fetch(url, {"X-Subscription-Token": key, "Accept": "application/json"})
            )
            rows = [
                dict(
                    url=x["url"],
                    title=x.get("title", ""),
                    snippet=x.get("description", ""),
                )
                for x in data["web"]["results"]
                if x["url"].startswith("https://")
            ]
            if rows:
                return dict(
                    status="ok",
                    provider="Brave",
                    query=query,
                    observed=now(),
                    sources=rows,
                )
        except Exception:
            pass
        providers.append("Brave")
    try:
        from ddgs import DDGS

        hits = DDGS(timeout=10).text(
            query[:300], region="us-en", backend="auto", max_results=8
        )
        rows = [
            dict(url=x["href"], title=x["title"], snippet=x.get("body", ""))
            for x in hits
            if x["href"].startswith("https://")
        ]
        if rows:
            return dict(
                status="ok",
                provider="DDGS",
                query=query,
                observed=now(),
                sources=rows,
                unavailable=providers,
            )
    except Exception:
        pass
    providers.append("DDGS")
    try:
        return dict(status="ok", **bing(query, False), unavailable=providers)
    except Exception:
        return dict(
            status="unavailable",
            sources=[],
            unavailable=providers + ["Bing (regional)"],
        )
