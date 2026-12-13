"""Minimal OpenRouter client."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

URL = "https://openrouter.ai/api/v1/chat/completions"

def chat(settings, messages):
    body = json.dumps({"model": settings.model, "messages": messages, "max_tokens": settings.max_tokens, "temperature": 0.4}).encode()
    req = Request(URL, data=body, headers={"Authorization": "Bearer " + settings.api_key, "Content-Type": "application/json", "X-Title": "Shobhit Affiliate Workbench"}, method="POST")
    try:
        with urlopen(req, timeout=90) as response:
            data = json.loads(response.read().decode())
    except HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", "replace")
        raise RuntimeError(f"OpenRouter HTTP {exc.code}: {detail}") from None
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"OpenRouter connection failed: {exc}") from None
    try:
        return data["choices"][0]["message"]["content"], data.get("model", settings.model)
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("OpenRouter returned no usable answer") from None
