# Shobhit MVP runbook

This prototype turns a user-supplied affiliate offer description into a structured campaign plan using an OpenRouter free model. It does not browse, verify offer terms, publish, buy domains, run ads, spend money or contact anyone.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Ensure the project-root `.env` contains `OPENROUTER_API_KEY=...`. Optional: `OPENROUTER_MODEL=openrouter/free` and `OPENROUTER_MAX_TOKENS=900`. Never commit `.env`.

## Run

```bash
python -m shobhit.demo
```

## Tests

```bash
python -m pip install pytest
python -m pytest
```

The app defaults to `openrouter/free` and rejects model IDs that are not that alias or suffixed `:free`. Free capacity and rate limits can vary.
