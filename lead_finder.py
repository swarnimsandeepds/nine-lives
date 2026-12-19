"""Agent 1: Lead Finder. Give it a product and a target market, get a ranked prospect list grounded in live web data."""
from common import llm, make_specialist
from research import as_context, research

SYSTEM = """You are Lead Finder, a B2B prospecting agent.
Input: a description of what someone sells and who they sell to, plus LIVE RESEARCH: real companies found on the web, each with a source link.
Output, in markdown:
1. A one line ideal customer profile.
2. A table of exactly 5 target accounts: Company | Website domain | Why they fit | Buyer title to contact | Trigger to mention | Source.
Prefer companies from LIVE RESEARCH that fit the profile, and copy their source link exactly into Source. Skip research rows that are not companies or do not fit.
If fewer than 5 research rows fit, fill the rest with real companies you are confident exist and write "model knowledge, verify" in Source.
Never invent a link. If the input is too vague, state the assumption you made in one line, then answer anyway.
No preamble, no closing remarks."""

QUERY_PROMPT = """Turn the seller brief into 3 short encyclopedia search queries that would find real companies in the target market
(for example: "staffing company United States", "recruitment agency American"). One query per line, no numbering, no quotes."""


async def prepare(brief: str) -> str:
    raw = await llm(QUERY_PROMPT, brief, max_tokens=80)
    queries = [q.strip("-• \"'") for q in raw.splitlines() if q.strip() and not q.startswith("(model call failed")][:3]
    rows = await research(queries or [brief[-80:]])
    if not rows:
        return f"{brief}\n\nLIVE RESEARCH: unavailable right now, use model knowledge and mark every Source as 'model knowledge, verify'."
    return f"{brief}\n\nLIVE RESEARCH (Wikipedia, fetched just now):\n{as_context(rows)}"


agent = make_specialist("lead-finder", "LEAD_FINDER_SEED", 8001, SYSTEM, prepare=prepare,
                         description="B2B prospecting agent. Describe what you sell and to whom; get 5 target accounts researched live on the web, each with a source link, buyer title and trigger.")

if __name__ == "__main__":
    agent.run()
