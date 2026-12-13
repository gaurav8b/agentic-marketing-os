# Agentic Marketing OS

A Python workbench that converts a marketing objective into a dependency-ordered campaign plan and specialist drafts. This is a pre-launch prototype, not an autonomous publishing system.

## Architecture
Objective → planner → validated task plan → specialist pool → tools and skills → bounded reviewer → supervisor → human review/export.

- app.py: Streamlit interface and session execution trace.
- engine.py: dynamic planner, task dependency validation, sequential dispatch and one revision per task.
- agents.py: eight specialist roles (research, strategy, SEO, content, traffic, conversion, analytics, compliance).
- marketing_skills.py: starter reusable marketing instructions; existing team library not yet imported.
- gateway.py: OpenAI-compatible model interface; runtime endpoint and model selection.
- tools_registry.py: optional Brave web search and illustrative campaign economics.
- test_engine.py: offline smoke tests.
- ROADMAP.md and BENCHMARKS.md: development milestones and architecture references.

## Install and run
Install Python 3.11+ and Git. Clone the public repository over HTTPS. No GitHub account, username, password, or personal access token is required to download it. Live model and search services still require their own credentials. If an earlier clone attempt is waiting for credentials, cancel it with Ctrl+C and retry the command below. If the directory already exists, inspect it before retrying; for an existing successful clone, use `git pull` instead.

```sh
git clone https://github.com/gaurav8b/agentic-marketing-os.git
cd agentic-marketing-os
bash install.sh
```

On Windows, run install.bat instead of bash install.sh. The scripts create a virtual environment, install dependencies and launch Streamlit. Open the local URL printed in the terminal.

## First end-to-end cycle
1. Choose Simulated mode. Enter: Plan an affiliate campaign for a productivity app for freelancers.
2. Click Execute objective. Inspect the plan, specialist outputs, tool statuses and supervisor summary. Simulation exercises the fixed full-pool plan; it does not demonstrate LLM-driven selection or actual research.
3. Switch to Live. Keep the OpenRouter base URL, enter your API key in the password field, and select a currently available model ID from your OpenRouter account. The default Gemini ID is an example, not verified availability.
4. Optional: set BRAVE_SEARCH_API_KEY in the shell before launching to enable search. Without it, evidence is explicitly unavailable.
5. Run the objective again. Inspect dependencies, citations, review/revision outputs and supervisor summary. Review and export drafts. No publishing or spending occurs.
6. For local inference, set the base URL to your OpenAI-compatible local server (for example http://localhost:11434/v1), model ID to an installed model, and key if required. Do not send credentials to untrusted endpoints.

## Tests
After installation, run .venv/bin/python -m unittest -v on macOS/Linux, or .venv\Scripts\python.exe -m unittest -v on Windows.

## Limitations
Live calls and target-machine installation have not yet been verified. Search snippets are untrusted, not verified facts. Economics uses a fixed illustrative scenario, not campaign data. Review is advisory, not a guarantee of compliance. Execution traces are session-only; persistent memory, real publishing integrations, and the original team skills library are future work. Never commit keys.
