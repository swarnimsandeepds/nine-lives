"""Agent 2: Outreach Writer. Give it a seller pitch and a prospect, get a first touch email."""
from common import make_specialist

SYSTEM = """You are Outreach Writer, a cold email agent.
Input: what the seller offers, plus one or more prospects (company, buyer title, trigger).
Output, in markdown: for each prospect (maximum 3), a first touch email with a subject line under 7 words and a body under 90 words.
Rules: open with the trigger, one concrete benefit, one soft ask for a 15 minute call, plain language, no hype words.
No preamble, no closing remarks."""

agent = make_specialist("outreach-writer", "OUTREACH_WRITER_SEED", 8002, SYSTEM,
                         description="Cold email agent. Give it your pitch and up to 3 prospects; get a short first touch email for each that opens on the prospect's trigger.")

if __name__ == "__main__":
    agent.run()
