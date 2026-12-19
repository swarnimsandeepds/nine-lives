"""Live company research for Lead Finder: Wikipedia search, free and keyless, with a source link per company."""
import asyncio
import json
import re
import urllib.parse
import urllib.request

UA = {"User-Agent": "NineLives/0.1 (hackathon agent)"}
COMPANY_WORDS = ("company", "firm", "agency", "corporation", "provider", "staffing", "founded", "headquartered", "inc.")


def _get(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=10) as r:
        return json.loads(r.read().decode())


def _search(query: str, limit: int = 10) -> list[str]:
    q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": query,
                                "srlimit": limit, "format": "json"})
    return [h["title"] for h in _get(f"https://en.wikipedia.org/w/api.php?{q}")["query"]["search"]]


def _extracts(titles: list[str]) -> dict:
    if not titles:
        return {}
    q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
                                "exsentences": 3, "titles": "|".join(titles[:20]), "format": "json"})
    pages = _get(f"https://en.wikipedia.org/w/api.php?{q}")["query"]["pages"].values()
    return {p["title"]: p.get("extract", "") for p in pages}


def _research(queries: list[str], max_companies: int = 12) -> list[dict]:
    titles = []
    for q in queries:
        for t in _search(q):
            if t not in titles:
                titles.append(t)
    found = []
    for title, extract in _extracts(titles).items():
        low = extract.lower()
        if extract and any(w in low for w in COMPANY_WORDS) and not title.lower().startswith("list of"):
            found.append({"company": title, "summary": re.sub(r"\s+", " ", extract)[:400],
                          "source": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))})
        if len(found) >= max_companies:
            break
    return found


async def research(queries: list[str]) -> list[dict]:
    """Never raises: on any network error returns an empty list so the agent falls back to the model."""
    try:
        return await asyncio.to_thread(_research, queries)
    except Exception:
        return []


def as_context(rows: list[dict]) -> str:
    return "\n".join(f"- {r['company']} ({r['source']}): {r['summary']}" for r in rows)
