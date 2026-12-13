"""Source-grounded retrieval and measured channel feedback for a local workspace."""

import csv, io, json, re, sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path


def skill():
    return (Path(__file__).parent / "skills/affiliate/SKILL.md").read_text()


def retrieve(pages, query, limit=5):
    """Rank passages using BM25. Rebuild from current persisted snapshots to avoid stale entries."""
    terms = list(dict.fromkeys(re.findall(r"[a-z0-9]{3,}", query.casefold())))[:24]
    if not terms:
        return []
    db = sqlite3.connect(":memory:")
    try:
        db.execute(
            "CREATE VIRTUAL TABLE passages USING fts5(url UNINDEXED,observed UNINDEXED,body)"
        )
        for page in pages:
            body = page.get("text", "")
            for i in range(0, len(body), 850):
                db.execute(
                    "INSERT INTO passages VALUES(?,?,?)",
                    (page["url"], page.get("observed"), body[i : i + 1050]),
                )
        rows = db.execute(
            "SELECT url,observed,body FROM passages WHERE passages MATCH ? ORDER BY rank LIMIT ?",
            (" OR ".join('"' + t + '"' for t in terms), limit),
        )
        return [dict(url=u, observed=d, passage=b) for u, d, b in rows]
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


def archive_context(root, goal):
    pages = []
    for path in Path(root).glob("*/state.json"):
        try:
            state = json.loads(path.read_text())
            if state.get("goal", "").casefold() != goal.casefold():
                continue
            for name in ("Market", "Merchant terms", "Programs"):
                pages.extend(state["results"].get(name, {}).get("pages", []))
        except (OSError, ValueError, AttributeError, KeyError):
            continue
    return retrieve(
        list(
            {
                p["url"]: p for p in sorted(pages, key=lambda p: p.get("observed", ""))
            }.values()
        ),
        goal + " market growth commission demand",
        4,
    )


def channel_report(raw):
    if len(raw) > 1000000:
        raise ValueError()
    seen = set()
    totals = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        day = date.fromisoformat(row["date"])
        name = row["channel"].strip().lower()
        if (
            day > date.today()
            or not re.fullmatch(r"[a-z0-9 _.-]{1,60}", name)
            or (day, name) in seen
        ):
            raise ValueError()
        seen.add((day, name))
        clicks, orders = int(row["clicks"]), int(row["approved_orders"])
        if min(clicks, orders) < 0 or not re.fullmatch(
            r"-?\d{1,12}(?:\.\d{1,2})?", row["net_usd"]
        ):
            raise ValueError()
        values = totals.setdefault(name, [0, 0, Decimal(0)])
        values[0] += clicks
        values[1] += orders
        values[2] += Decimal(row["net_usd"])
    if not seen:
        raise ValueError()
    return dict(
        origin="Publisher-supplied network report",
        start=str(min(seen)[0]),
        end=str(max(seen)[0]),
        channels=[
            dict(
                channel=n,
                clicks=c,
                approved_orders=o,
                net_usd=str(v),
                net_per_click=round(float(v / c), 4) if c else None,
            )
            for n, (c, o, v) in totals.items()
        ],
    )


def network_history(root, goal):
    rows = []
    for path in Path(root).glob("*/network.json"):
        try:
            data = json.loads(path.read_text())
            if data["goal"].casefold() == goal.casefold():
                rows.append(data)
        except (KeyError, ValueError, OSError, AttributeError):
            continue
    return sorted(rows, key=lambda x: x["end"], reverse=True)[:3]
