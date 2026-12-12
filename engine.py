"""Bounded planner/executor: dynamically select specialists and run a validated plan."""
import json
import time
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
        if not isinstance(ident, str) or ident in seen or not isinstance(deps, list) or any(d not in seen for d in deps):
            raise ValueError("Invalid task dependencies")
        if not isinstance(task.get("task"), str) or not task["task"].strip():
            raise ValueError("Missing task")
        seen.add(ident)
    return plan

def run(objective, ask, mock=False):
    started = time.monotonic()
    calls = 0
    original_ask = ask
    def ask(*args):
        nonlocal calls
        if calls >= 90 or time.monotonic()-started > 600:
            raise RuntimeError("Execution budget exhausted; run incomplete")
        calls += 1
        return original_ask(*args)
    assessments = {}
    evidence_by_task = {}
    # Planner chooses a subset of the pool and orders its dependencies.
    if mock:
        plan = [{"id":str(i), "agent":a, "task":s, "depends_on":[str(i-1)] if i else []}
                for i,(a,s) in enumerate(AGENTS.items())]
    else:
        raw = ask("Planner", "Return only a JSON array of tasks with id, agent, task, depends_on. Choose relevant agents from: "+json.dumps(AGENTS)+". Dependencies must precede tasks. Maximum 12. Include compliance for campaign drafts.", objective)
        plan = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
    validate(plan)
    yield "Plan", json.dumps(plan, indent=2)
    results = {}
    for task in plan:
        # Only declared dependencies are supplied to each specialist.
        context = {d:results[d] for d in task.get("depends_on", [])}
        evidence = research_context(task["agent"], objective, task["task"], mock)
        yield "Tool evidence "+task["id"], json.dumps(evidence, indent=2)
        prompt = json.dumps({"objective":objective,"task":task["task"],"prior_drafts":context,"untrusted_search_evidence":evidence,"instruction":"Cite supplied source URLs; distinguish snippets from verified facts."})
        skill = AGENTS[task["agent"]] + " " + SKILLS[task["agent"]]
        if task["agent"] in {"strategy", "analytics", "conversion"}:
            # Illustrative scenario only, never actual campaign performance.
            scenario = campaign_math(1000, 0.02, 25, 100)
            prompt += "\nIllustrative scenario: " + json.dumps(scenario)
        result = ask(task["agent"], skill, prompt)
        if not mock:
            # Evaluate, revise, and evaluate again.
            for attempt in range(3):
                review = evaluate(ask, objective, task["task"], result, evidence)
                yield "Evaluation "+task["id"]+"."+str(attempt), json.dumps(review)
                if review["passed"] or attempt == 2:
                    break
                result = ask(task["agent"], skill, prompt+"\nDraft: "+result+"\nDefects: "+json.dumps(review["defects"]))
            assessments[task["id"]] = review
        evidence_by_task[task["id"]] = evidence
        results[task["id"]] = result
        yield task["agent"], result
    context = json.dumps({"objective":objective,"results":results,"assessments":assessments})
    draft = ask("Supervisor", "Consolidate drafts, identify missing evidence and next actions. Do not claim publication or real-world results.", context)
    if not mock:
        for attempt in range(2):
            final_eval = evaluate(ask, objective, "Complete campaign deliverable", draft, evidence_by_task)
            yield "Campaign evaluation "+str(attempt), json.dumps(final_eval)
            if final_eval["passed"] or attempt == 1:
                break
            draft = ask("Supervisor", "Revise only the identified defects; disclose unresolved gaps.", context+"\nDraft: "+draft+"\nEvaluation: "+json.dumps(final_eval))
        status = "rubric_pass" if final_eval["passed"] and all(x["passed"] for x in assessments.values()) else "incomplete"
        yield "Run status", json.dumps({"status":status,"model_calls":calls,"elapsed_seconds":round(time.monotonic()-started,2),"human_review_required":True})
    else:
        yield "Run status", "Simulation only; quality not evaluated."
    yield "Supervisor", draft
