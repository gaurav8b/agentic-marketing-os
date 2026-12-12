"""Bounded planner/executor: dynamically select specialists and run a validated plan."""
import json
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
            # One bounded review/revision per task, no unbounded loops.
            review = ask("Reviewer", "Identify concrete defects and missing evidence. Return PASS if none.", result)
            yield "Review "+task["id"], review
            if review.strip().upper() != "PASS":
                result = ask(task["agent"], skill, prompt+"\nDraft: "+result+"\nReview: "+review)
        results[task["id"]] = result
        yield task["agent"], result
    yield "Supervisor", ask("Supervisor", "Consolidate drafts, identify missing evidence and next actions. Do not claim publication or real-world results.", json.dumps({"objective":objective,"results":results}))
