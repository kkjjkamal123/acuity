"""One OpenAI-compatible client for OpenRouter, NVIDIA NIM and local Ollama. Model spec = 'provider:model_id'."""
from __future__ import annotations

import base64
import os
import time

from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

PROVIDERS = {
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "nim": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY"),
    "ollama": ("http://localhost:11434/v1", None),
}
_clients: dict = {}


def client(provider: str) -> OpenAI:
    if provider not in _clients:
        url, env = PROVIDERS[provider]
        key = os.environ.get(env) if env else "ollama"
        if not key:
            raise SystemExit(f"Set {env} to use provider '{provider}'")
        _clients[provider] = OpenAI(base_url=url, api_key=key, timeout=180, max_retries=0)
    return _clients[provider]


def ask(spec: str, prompt: str, png: bytes | None, max_tokens: int = 2048) -> dict:
    provider, model = spec.split(":", 1)
    content = [{"type": "text", "text": prompt}]
    if png is not None:
        url = "data:image/png;base64," + base64.b64encode(png).decode()
        content.insert(0, {"type": "image_url", "image_url": {"url": url}})
    for attempt in range(7):
        t0 = time.time()
        try:
            r = client(provider).chat.completions.create(
                model=model, messages=[{"role": "user", "content": content}], temperature=0, max_tokens=max_tokens)
            return {"raw": r.choices[0].message.content or "", "latency": round(time.time() - t0, 2),
                    "usage": r.usage.model_dump() if r.usage else None}
        except (RateLimitError, APIConnectionError) as e:
            err = e
        except APIStatusError as e:
            if e.status_code < 500:
                return {"raw": "", "error": f"{e.status_code}: {str(e)[:300]}"}
            err = e
        time.sleep(min(60, 2 ** attempt * 2))
    return {"raw": "", "error": f"gave up: {str(err)[:300]}"}
