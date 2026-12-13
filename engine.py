"""Bounded planner/executor: dynamically select specialists and run a validated plan."""
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from evaluation import evaluate
from agents import AGENTS
from tools_registry import research_context, campaign_math
from marketing_skills import SKILLS

def validate(plan):
    # Dependencies must refer to earlier tasks; this prevents cycles.
    if not isinstance(plan, list) or not 1 <= len(plan) <= 12:
        raise ValueError("Expected 1–12 tasks")
    seen = set()
    for task in plan:
        if not isinstance(task, dict) or task.get("agent") not in AGENTS:
            raise ValueError("Unknown specialist")
        ident = task.get("id")
        deps = task.get("depends_on", [])
        if not isinstance(ident, str) or not ident.strip() or ident in seen:
            raise ValueError(f"Task id must be a unique nonempty string: {ident!r}")
        if not isinstance(deps, list):
            raise ValueError(f"Task {ident!r}: depends_on must be a list")
        for d in deps:
            if not isinstance(d, str) or d not in seen:
                raise ValueError(f"Task {ident!r}: dependency {d!r} must be an earlier string id")
        if not isinstance(task.get("task"), str) or not task["task"].strip():
            raise ValueError("Missing task")
        seen.add(ident)
    return plan

def run(objective, ask, mock=False, checkpoint=None, persist=None):
    checkpoint = checkpoint or {}
    persist = persist or (lambda state: None)
    started = time.monotonic()
    calls = 0
    original_ask = ask
    lock = Lock()
    def ask(*args):
        nonlocal calls
        with lock:
            if calls >= 90 or time.monotonic()-started > 1800:
                raise RuntimeError("Execution limit reached")
            calls += 1
        return original_ask(*args)
    assessments = {}
    evidence_by_task = {}
    # Planner chooses a subset of the pool and orders its dependencies.
    if checkpoint.get('plan'):
        plan = checkpoint['plan']
    elif mock:
        plan = [{"id":str(i), "agent":a, "task":s, "depends_on":[str(i-1)] if i else []}
                for i,(a,s) in enumerate(AGENTS.items())]
    else:
        skill = ("Return only a JSON array of 1–12 tasks with id, agent, task, depends_on. "
                 "Use unique string ids and arrays of string ids for dependencies. "
                 "Every dependency must refer to an earlier task; first task has []. Declare only genuine dependencies; independent tasks should have empty or shared dependencies. "
                 "Example: " + json.dumps([{"id":"1","agent":"research","task":"Research audience","depends_on":[]},{"id":"2","agent":"strategy","task":"Define strategy","depends_on":["1"]}]) +
                 ". Choose relevant agents from: " + json.dumps(AGENTS) + ". Include compliance for campaign drafts.")
        prompt = objective
        for attempt in range(3):
            raw = ask("Planner", skill, prompt)
            try:
                plan = json.loads(raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip())
                validate(plan)
                break
            except (ValueError, TypeError) as exc:
                yield "Planning diagnostic", f"Attempt {attempt+1}/3 rejected: {exc}"
                if attempt == 2:
                    plan = [{"id":"1","agent":"research","task":"Research audience and offer","depends_on":[]},{"id":"2","agent":"strategy","task":"Define campaign strategy","depends_on":["1"]},{"id":"3","agent":"content","task":"Draft landing page, emails and social posts","depends_on":["2"]},{"id":"4","agent":"seo","task":"Develop keyword plan","depends_on":["2"]},{"id":"5","agent":"traffic","task":"Develop acquisition plan","depends_on":["2"]},{"id":"6","agent":"analytics","task":"Define measurement plan","depends_on":["2"]},{"id":"7","agent":"conversion","task":"Design conversion tests","depends_on":["3"]},{"id":"8","agent":"compliance","task":"Review campaign claims and disclosures","depends_on":["3"]}]
                    break
                prompt = json.dumps({"objective":objective,"invalid_plan":raw[:16000],"validation_error":str(exc),"instruction":"Repair the plan and return the complete corrected JSON array only."})
    validate(plan)
    yield "Plan", json.dumps(plan, indent=2)
    results = {k:v for k,v in checkpoint.get('results', {}).items() if k in {t['id'] for t in plan}}
    def save():
        persist({'plan':plan,'results':results,'evidence':evidence_by_task})
    evidence_by_task.update(checkpoint.get('evidence', {}))
    save()
    for task in plan:
        if task['id'] in results:
            yield task['agent'], results[task['id']]
    def execute(task):
        context = {d:results[d] for d in task.get("depends_on", [])}
        evidence = research_context(task["agent"], objective, task["task"], mock)
        prompt = json.dumps({"objective":objective,"task":task["task"],"prior_drafts":context,"search_evidence":evidence.get("sources", []),"instruction":"Label assumptions. Cite only supplied sources. Produce concise useful marketing work. Do not mention implementation, agents, models, API keys or tokens. Never invent product claims or spend."})
        skill = AGENTS[task["agent"]] + " " + SKILLS[task["agent"]]
        if task["agent"] in {"strategy","analytics","conversion"}:
            prompt += "\nIllustrative economics, not actual performance: " + json.dumps(campaign_math(1000,0.02,25,100))
        if not mock and task["agent"] in {"research","seo"} and evidence.get("status") != "ok" and not evidence.get("sources"):
            raise RuntimeError("Required research evidence unavailable")
        result = ask(task["agent"], skill, prompt)
        if not result.strip():
            result = ask(task["agent"], skill, prompt + "\nReturn the requested marketing deliverable directly.")
        if not result.strip():
            raise ValueError("Empty draft")
        if not mock:
            for attempt in range(3):
                assessment = evaluate(ask, objective, task, result, evidence)
                if assessment["passed"]:
                    break
                if attempt == 2:
                    raise RuntimeError("Draft failed quality review: " + "; ".join(assessment["defects"]))
                result = ask(task["agent"], skill, prompt + "\nRevise this draft to address review defects: " + json.dumps({"draft":result,"review":assessment}))
        return result, evidence
    pending = {t["id"]:t for t in plan if t["id"] not in results}
    failures = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        while pending:
            ready = [t for t in pending.values() if all(d in results for d in t.get("depends_on", []))]
            if not ready:
                for ident in pending:
                    failures[ident] = "Required earlier work unavailable"
                break
            yield "Progress", "Preparing " + ", ".join(t["agent"] for t in ready)
            futures = {pool.submit(execute,t):t for t in ready}
            for future in as_completed(futures):
                task = futures[future]
                ident = task["id"]
                pending.pop(ident)
                try:
                    result, evidence = future.result()
                    results[ident] = result
                    evidence_by_task[ident] = evidence
                    save()
                    yield task["agent"], result
                except Exception as exc:
                    failures[ident] = type(exc).__name__
                    yield "Progress", "Some campaign work could not be completed; continuing where possible."
    if not results:
        yield "Run status", json.dumps({"status":"incomplete","human_review_required":True})
        return
    yield "Progress", "Reviewing campaign claims and assembling deliverables."
    context = json.dumps({"objective":objective,"results":results,"research_availability":{k:v.get("status") for k,v in evidence_by_task.items()},"assessments":assessments})
    try:
        draft = ask("Supervisor", "Consolidate drafts, identify missing evidence and next actions. Review claims and affiliate disclosures. Distinguish assumptions from facts. Use marketing language only. Do not claim publication or real-world results.", context)
    except Exception:
        yield "Run status", json.dumps({"status":"incomplete","human_review_required":True})
        return
    if not draft.strip():
        yield "Run status", json.dumps({"status":"incomplete","human_review_required":True})
        return
    yield "Supervisor", draft
    yield "Run status", json.dumps({"status":"incomplete" if failures else "draft_complete", "human_review_required":True, "failed_tasks":list(failures)})
