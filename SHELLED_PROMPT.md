# Prompt for Shelled Cloud (https://app.shelled.ai/cloud)

Import this repo (swarnimsandeepds/nine-lives), then paste:

---

Add a pytest suite for this uAgents 0.25.5 project and open one pull request. Do not change agent seeds, addresses, or the architecture; keep edits to tests/ plus tiny testability fixes if truly needed.

1. tests/test_broker.py, covering broker.py with a fake Context (in-memory storage dict, ctx.session, ctx.logger, and an async ctx.send that records (address, message)). Monkeypatch common.llm and tools.run_all so nothing hits the network, and set BROKER_SEED, LEAD_FINDER_SEED, OUTREACH_WRITER_SEED in the environment before importing broker.
   a. Full job flow: a user ChatMessage creates a job and hires Lead Finder; the Lead Finder reply moves it to outreach and hires Outreach Writer; the Outreach Writer reply runs the partners stage; the user receives one final ChatMessage whose text contains "Outbound pack", the leads, the emails and "Agents hired for this job".
   b. Wrong session fallback: a worker reply that arrives on a different ctx.session is still matched to the oldest job waiting on that worker.
   c. Timeout sweep: a job whose "at" is older than STALE_AFTER is shipped by sweep() as a partial pack whose text contains "No reply in time from" and names the silent agent.
   d. A partner agent configured in PARTNER_AGENTS that never answers does not block the pack, and is named as not answering.
2. tests/test_tools.py, covering tools.py: a prompt adapter from PURCHASED_PROMPTS, an API adapter from PURCHASED_APIS (mock urllib), a @purchase registered adapter, and that a raising or timing out adapter lands in the failed list while the others still return results.
3. Add pytest and pytest-asyncio to a requirements-dev.txt and a short "Tests" section to README.md with the run command.

Run the tests, make them pass, and include the passing output in the PR description.
