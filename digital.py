"""Original downloadable workbook and pre-launch sales copy."""

import html, json, re
from urllib.parse import urlsplit
from affiliate_execution import collect, excerpt
from evaluation import decode, evaluate
from workspace import execute, NeedInput
from playbooks import GUIDES
from feedback import enforce


def validate_market(report, pages):
    domains = set()
    for k in ("problem", "competitor"):
        item = report[k]
        quote = item["quote"]
        if len(quote) < 15 or quote not in pages[item["url"]]:
            raise ValueError()
        domains.add(urlsplit(item["url"]).hostname.removeprefix("www."))
    if len(domains) < 2 or not re.search(
        r"(?:USD\s*|\$)\d", report["competitor"]["quote"]
    ):
        raise ValueError()
    if (
        type(report["test_price_usd"]) not in (int, float)
        or not 0 < report["test_price_usd"] < 100000
    ):
        raise ValueError()
    if not all(
        isinstance(report[k], str) and report[k].strip()
        for k in ("concept", "rationale", "validation_test")
    ):
        raise ValueError()


def studio(path, goal, ask, brand=None, key=None):
    def assess(inputs):
        pages = {
            p["url"]: excerpt(p)["text"] for r in inputs.values() for p in r["pages"]
        }
        task = (
            GUIDES["Demand"][2]
            + GUIDES["Pricing"][2]
            + """ Choose one original digital workbook for the user's market. Return JSON with problem and competitor (each {url,quote}, exact passages from different publishers, competitor must show a comparable single USD price), concept, rationale, validation_test (strings) and numeric test_price_usd. Assess whether a modest discount makes sense, never invent savings or profitability. Decline with {} if unsupported."""
        )
        for _ in range(2):
            try:
                report = decode(
                    ask("Product research", task, json.dumps([goal, pages]))
                )
                validate_market(report, pages)
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
            verdict = evaluate(ask, goal, task, report, pages)
            if verdict["passed"]:
                return dict(report=report, review=verdict)
        raise NeedInput(
            "No defensible market comparison. Try a narrower audience or product category."
        )

    def produce(inputs):
        report = inputs["Opportunity"]["report"]
        prompt = "Write a complete original practical Markdown workbook with at least three exercises, fillable prompts, one clearly labelled worked example and a checklist. No outline-only response or copied material."

        def generate(role, task, data):
            feedback = []
            for _ in range(2):
                draft = ask(role, task, json.dumps([data, brand, feedback]))
                if not draft.strip():
                    continue
                verdict = evaluate(ask, goal, task, draft, data)
                if verdict["passed"]:
                    enforce(brand or {}, draft)
                    return draft
                feedback = verdict["defects"]
            raise NeedInput("Draft did not pass review. Resume to revise.")

        book = generate("Author", prompt, report)
        copy = generate(
            "Copywriter",
            "Write concise plain text sales copy describing the audience, contents, limitations and one specific exercise. No price, testimonials, guarantees or unsubstantiated claims.",
            book,
        )
        title = html.escape(report["concept"])
        page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>{title}</title><style>body{{font:18px/1.6 system-ui;max-width:680px;margin:auto;padding:5vw;color:#183246}}p{{white-space:pre-wrap}}a{{color:#075e56}}</style><main><small>Private preview · unavailable for purchase</small><h1>{title}</h1><p>{html.escape(copy)}</p><strong>Proposed price USD {report["test_price_usd"]:.2f}</strong><p><a href="workbook.md" download>Review the workbook</a></p></main></html>"""
        return {
            "workbook.md": book,
            "index.html": page,
            "research.json": json.dumps(inputs["Opportunity"], indent=2),
        }

    return execute(
        path,
        goal,
        {
            "Demand": (
                [],
                lambda _: collect(
                    [goal + " biggest challenges", goal + " common problems"], key
                ),
            ),
            "Pricing": (
                [],
                lambda _: collect(
                    [goal + " workbook price USD", goal + " digital template gumroad"],
                    key,
                ),
            ),
            "Opportunity": (["Demand", "Pricing"], assess),
            "Product": (["Opportunity"], produce),
        },
    )
