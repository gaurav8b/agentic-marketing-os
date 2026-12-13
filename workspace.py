"""Project-local, resumable graph for read-only work and local deliverables."""

import json
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from pathlib import Path
from filelock import FileLock
from autonomous import save


class NeedInput(Exception):
    pass


def execute(path, goal, jobs, progress=lambda _: None):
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
                    except NeedInput as e:
                        errors[name] = str(e)
                    except Exception as e:
                        errors[name] = (
                            "Check service access and retry."
                            if getattr(e, "status_code", None) in (401, 403)
                            else "Could not finish. Retry or change the source or service."
                        )
                    save(path, state)
        state["status"] = "paused" if pending or errors else "ready"
        save(path, state)
        return state
