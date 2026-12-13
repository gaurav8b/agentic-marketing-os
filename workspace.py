"""Project-local, resumable graph for read-only work and local deliverables."""

import json
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from pathlib import Path
from filelock import FileLock
from autonomous import save


class NeedInput(Exception):
    pass


def execute(path, goal, jobs, progress=lambda _: None, *, recovery=None):
    """Each job is (dependencies, function). A function sees only its finished prerequisites."""
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with FileLock(str(path) + ".lock", timeout=0):
        state = (
            json.loads(path.read_text())
            if path.exists()
            else dict(goal=goal, results={})
        )
        if state["goal"] != goal:
            raise ValueError("Different project")
        results = state["results"]
        jobs = dict(jobs)
        alternatives = dict(recovery or {})
        pending = set(jobs) - results.keys()
        running = {}
        errors = state["errors"] = {}
        with ThreadPoolExecutor(4) as pool:
            while pending or running:
                for name in list(pending):
                    deps, fn = jobs[name]
                    if all(k in results for k in deps):
                        progress(name)
                        running[pool.submit(fn, {k: results[k] for k in deps})] = name
                        pending.remove(name)
                if not running:
                    break
                for future in wait(running, return_when=FIRST_COMPLETED).done:
                    name = running.pop(future)
                    try:
                        results[name] = future.result()
                        errors.pop(name, None)
                    except NeedInput as e:
                        errors[name] = str(e)
                        if name in alternatives:
                            jobs[name] = alternatives.pop(name)
                            pending.add(name)
                    except Exception as e:
                        messages = {
                            401: "Reconnect the service under Service access and resume.",
                            403: "This connection lacks permission. Check Service access.",
                            429: "The service has reached its request limit. Wait or switch to another free model and resume.",
                            400: "The service rejected this request. Try a model with a larger context window.",
                            402: "This route requested payment. Choose a free service and resume.",
                        }
                        errors[name] = messages.get(
                            getattr(e, "status_code", None),
                            "Could not finish. Retry or change the source or service.",
                        )
                        if (
                            isinstance(e, TimeoutError)
                            or type(e).__name__ == "APITimeoutError"
                        ):
                            errors[name] = (
                                "The service timed out. Your research is saved. Resume or choose another free model."
                            )
                    save(path, state)
        state["status"] = "paused" if pending or errors else "ready"
        save(path, state)
        return state
