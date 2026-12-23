"""Model access, all zero-cost: subscription CLIs (Claude Code, Codex) plus OpenAI-compatible free tiers
(Gemini AI Studio, NVIDIA NIM, local Ollama). Model spec = 'provider:model_id'."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
import time

from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

PROVIDERS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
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


NO_TOOLS = ["shell_tool", "unified_exec", "apps", "browser_use", "browser_use_external", "in_app_browser",
            "view_image", "sleep_tool", "tool_suggest"]
INTROSPECTION = {"list_mcp_resources", "list_mcp_resource_templates"}
SYSTEM = "You answer questions about images. Follow the requested output format exactly."


def ask_cli(provider: str, model: str, prompt: str, png: bytes | None) -> dict:
    """Subscription models through their vendors' own CLIs: 'claude:<model>' (Claude Code), 'codex:<model>'."""
    t0 = time.time()
    if provider == "claude":
        content = [{"type": "text", "text": prompt}]
        if png is not None:
            content.insert(0, {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                           "data": base64.b64encode(png).decode()}})
        msg = json.dumps({"type": "user", "message": {"role": "user", "content": content}})
        cmd = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
               "--model", model, "--system-prompt", SYSTEM, "--tools", "", "--strict-mcp-config",
               "--no-session-persistence"]
        p = subprocess.run(cmd, input=msg, capture_output=True, text=True, timeout=300)
        res = [d for d in (json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")) if d.get("type") == "result"]
        if not res or res[-1].get("is_error"):
            return {"raw": "", "error": str(res[-1].get("result") or res[-1].get("subtype") if res else p.stderr)[:300]}
        return {"raw": res[-1]["result"], "latency": round(time.time() - t0, 2), "usage": res[-1].get("usage")}
    with tempfile.TemporaryDirectory() as d:  # codex: an agent, so lock it down to pure vision
        cmd = ["codex", "exec", "--json", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "-m", model,
               "-c", 'web_search="disabled"', "-c", "mcp_servers={}"]  # no web search, no user MCP servers
        for feat in NO_TOOLS:  # no shell/python to measure pixels, no browser: the answer must come from looking
            cmd += ["--disable", feat]
        if png is not None:
            open(os.path.join(d, "task.png"), "wb").write(png)
            cmd += ["-i", os.path.join(d, "task.png")]
        p = subprocess.run(cmd + ["--", prompt], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=300, cwd=d)
        msgs, tools = [], []
        for line in p.stdout.splitlines():
            try:
                item = json.loads(line).get("item") or {}
            except json.JSONDecodeError:
                continue
            if item.get("type") == "agent_message":
                msgs.append(item.get("text", ""))
            elif item.get("type") == "mcp_tool_call" and item.get("tool") in INTROSPECTION:
                continue  # built-in self-listing with no servers configured: returns nothing, carries no information
            elif item.get("type") not in (None, "reasoning"):
                tools.append(f'{item.get("type")}:{item.get("tool", "")}'.rstrip(":"))
        if not msgs:
            return {"raw": "", "error": (p.stderr or p.stdout)[-300:]}
        return {"raw": msgs[-1], "latency": round(time.time() - t0, 2), "tools": tools}


def ask(spec: str, prompt: str, png: bytes | None, max_tokens: int = 2048) -> dict:
    provider, model = spec.split(":", 1)
    if provider in ("claude", "codex"):
        try:
            return ask_cli(provider, model, prompt, png)
        except subprocess.TimeoutExpired as e:  # one slow reply must not abort the whole run
            return {"raw": "", "error": f"timed out after {e.timeout:.0f} s"}
    content = [{"type": "text", "text": prompt}]
    if png is not None:
        url = "data:image/png;base64," + base64.b64encode(png).decode()
        content.insert(0, {"type": "image_url", "image_url": {"url": url}})
    for attempt in range(7):
        t0 = time.time()
        try:
            r = client(provider).chat.completions.create(
                model=model, messages=[{"role": "user", "content": content}], temperature=0, max_tokens=max_tokens,
                # Local thinking models (Qwen3-VL) otherwise spend the whole budget reasoning and return nothing.
                extra_body={"reasoning_effort": "none"} if provider == "ollama" else None)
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
