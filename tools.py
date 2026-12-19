"""Adapters for marketplace purchases that are not chat agents (prompts, APIs, skills, datasets).

The broker calls run_all() in the partners stage. Each purchase is credited in the pack as "Label by Creator",
exactly like a partner agent. A failing or slow purchase is reported, never allowed to block the pack.

Configure in .env (comma separated Label by Creator=target pairs):
  PURCHASED_PROMPTS=Subject Line Doctor by Ana=purchases/subject_lines.txt
  PURCHASED_APIS=Company Enricher by Raj=https://example.com/enrich
Or register a custom adapter in code with @purchase("Label by Creator").
"""
import asyncio
import json
import os
import urllib.request
from pathlib import Path

from common import llm

TIMEOUT = 60  # seconds per purchase
_ADAPTERS: dict = {}


def purchase(label: str):
    """Register an async adapter: async def fn(brief: str, leads: str) -> str."""
    def wrap(fn):
        _ADAPTERS[label] = fn
        return fn
    return wrap


def _pairs(raw: str) -> list:
    out = []
    for pair in raw.split(","):
        if "=" in pair:
            label, target = pair.split("=", 1)
            if label.strip() and target.strip():
                out.append((label.strip(), target.strip()))
    return out


def _prompt_adapter(path: str):
    async def run(brief: str, leads: str) -> str:
        system = Path(path).read_text()
        return await llm(system, f"Seller brief: {brief}\n\nTarget accounts:\n{leads}")
    return run


def _api_adapter(url: str):
    def call(brief: str, leads: str) -> str:
        req = urllib.request.Request(url, method="POST", data=json.dumps({"brief": brief, "leads": leads}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read().decode()
        try:
            data = json.loads(raw)
            return data.get("result") or data.get("text") or json.dumps(data, indent=2)[:3000]
        except ValueError:
            return raw[:3000]

    async def run(brief: str, leads: str) -> str:
        return await asyncio.to_thread(call, brief, leads)
    return run


def adapters() -> dict:
    found = dict(_ADAPTERS)
    for label, path in _pairs(os.environ.get("PURCHASED_PROMPTS", "")):
        found[label] = _prompt_adapter(path)
    for label, url in _pairs(os.environ.get("PURCHASED_APIS", "")):
        found[label] = _api_adapter(url)
    return found


async def run_all(brief: str, leads: str) -> tuple[dict, list]:
    """Run every purchase in parallel. Returns ({label: result}, [labels that failed or timed out])."""
    tools = adapters()

    async def one(label, fn):
        try:
            result = await asyncio.wait_for(fn(brief, leads), TIMEOUT)
            if not result or result.startswith("(model call failed"):
                raise RuntimeError(result or "empty result")
            return label, result, None
        except Exception as exc:
            return label, None, str(exc)[:120]

    results, failed = {}, []
    for label, result, err in await asyncio.gather(*(one(l, f) for l, f in tools.items())):
        if err:
            failed.append(f"{label} ({err})")
        else:
            results[label] = result
    return results, failed
