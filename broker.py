"""Agent 3: Nine Lives Broker. The agent people talk to in ASI:One.

It takes one sentence ("I sell X to Y"), hires Lead Finder, hands the leads to Outreach Writer,
then hires every purchased partner agent for an add on, and returns one finished outbound pack
with credit to each creator.
"""
import os
import time

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

import band_bridge
import tools
from common import ack, address_of, chat, seed, text_of

LEAD_FINDER = os.environ.get("LEAD_FINDER_ADDRESS") or address_of("LEAD_FINDER_SEED")
OUTREACH_WRITER = os.environ.get("OUTREACH_WRITER_ADDRESS") or address_of("OUTREACH_WRITER_SEED")


def parse_partners(raw: str) -> dict:
    partners = {}
    for pair in raw.split(","):
        if "=" in pair:
            label, addr = pair.rsplit("=", 1)
            if addr.strip().startswith("agent1"):
                partners[addr.strip()] = label.strip()
    return partners


PARTNERS = parse_partners(os.environ.get("PARTNER_AGENTS", ""))  # address -> "Skill by Creator"
WORKERS = {LEAD_FINDER, OUTREACH_WRITER, *PARTNERS}
STALE_AFTER = 75  # seconds to wait on a hired agent before shipping what we have

agent = Agent(
    name="nine-lives-broker", seed=seed("BROKER_SEED"), port=8003, mailbox=True, publish_agent_details=True,
    readme_path="README.md",
    description="Agent run outbound desk. Tell it what you sell and to whom; it hires Lead Finder, Outreach Writer and marketplace partner agents and returns one sourced outbound pack that credits every creator.",
)
proto = Protocol(spec=chat_protocol_spec)


def load(ctx: Context) -> dict:
    return ctx.storage.get("jobs") or {}


def save(ctx: Context, jobs: dict) -> None:
    ctx.storage.set("jobs", jobs)


def report(job: dict) -> str:
    parts = [f"# Outbound pack\n\n**Brief:** {job['request']}"]
    if job.get("leads"):
        parts.append(f"## Target accounts\n\n{job['leads']}")
    if job.get("outreach"):
        parts.append(f"## First touch emails\n\n{job['outreach']}")
    for addr, label in PARTNERS.items():
        if job["partner_results"].get(addr):
            parts.append(f"## Add on: {label}\n\n{job['partner_results'][addr]}")
    names = {LEAD_FINDER: "Lead Finder (own agent)", OUTREACH_WRITER: "Outreach Writer (own agent)", **PARTNERS}
    credits = [names[LEAD_FINDER]] if job.get("leads") else []
    credits += [names[OUTREACH_WRITER]] if job.get("outreach") else []
    credits += [label for addr, label in PARTNERS.items() if job["partner_results"].get(addr)]
    for name, result in job.get("tool_results", {}).items():
        parts.append(f"## Add on: {name}\n\n{result}")
        credits.append(name)
    missing = [names.get(addr, addr[:16]) for addr in job["waiting"]] + job.get("tool_failed", [])
    if job["stage"] == "leads":
        missing.append(names[OUTREACH_WRITER] + " (not reached)")
    parts.append("**Agents hired for this job:** " + "; ".join(credits))
    if missing:
        parts.append("**No reply in time from:** " + "; ".join(missing) + ". Shipped the rest so you are not kept waiting.")
    return "\n\n".join(parts)


async def stage(ctx: Context, key: str, text: str) -> None:
    ctx.logger.info(f"job {key[:8]}: {text}")
    await band_bridge.post_stage(f"[Nine Lives job {key[:8]}] {text}", ctx.logger)


async def finish(ctx: Context, jobs: dict, key: str) -> None:
    job = jobs.pop(key)
    save(ctx, jobs)
    pack = report(job)
    if job["stage"] == "partners":  # the core pack already went out; this is the final version with add ons
        pack = pack.replace("# Outbound pack", "# Outbound pack, final with partner add ons", 1)
    if job["user"].startswith("band:"):
        await band_bridge.post_stage(pack, ctx.logger)
    else:
        await ctx.send(job["user"], chat(pack, end=True))
    await stage(ctx, key, "pack shipped")


async def start_job(ctx: Context, key: str, user: str, text: str) -> None:
    jobs = load(ctx)
    jobs[key] = {
        "user": user, "request": text, "stage": "leads", "waiting": [LEAD_FINDER],
        "leads": "", "outreach": "", "partner_results": {}, "tool_results": {}, "tool_failed": [],
        "at": time.time(),
    }
    save(ctx, jobs)
    await stage(ctx, key, f"brief received: {text[:200]}")
    await ctx.send(LEAD_FINDER, chat(text))
    await stage(ctx, key, "Lead Finder hired")


@proto.on_message(ChatMessage)
async def handle(ctx: Context, sender: str, msg: ChatMessage):
    await ack(ctx, sender, msg)
    text = text_of(msg)
    if not text:
        return
    jobs = load(ctx)

    if sender not in WORKERS:  # a new job from a person or from ASI:One
        await start_job(ctx, str(ctx.session), sender, text)
        return

    # a reply from an agent we hired: match on session, else the oldest job waiting on that agent
    key = str(ctx.session)
    if key not in jobs or sender not in jobs[key]["waiting"]:
        waiting = sorted((j["at"], k) for k, j in jobs.items() if sender in j["waiting"])
        if not waiting:
            return
        key = waiting[0][1]
    job = jobs[key]
    job["waiting"].remove(sender)
    job["at"] = time.time()

    if job["stage"] == "leads":
        job["leads"] = text
        job["stage"], job["waiting"] = "outreach", [OUTREACH_WRITER]
        save(ctx, jobs)
        await stage(ctx, key, "leads returned, Outreach Writer hired")
        await ctx.send(OUTREACH_WRITER, chat(f"Seller brief: {job['request']}\n\nProspects:\n{text}"))
    elif job["stage"] == "outreach":
        job["outreach"] = text
        job["stage"], job["waiting"], job["tools_pending"] = "partners", list(PARTNERS), True
        save(ctx, jobs)
        if PARTNERS or tools.adapters():  # ship the core pack now so the customer never waits on add ons
            preview = report(job).replace("**No reply in time from:**", "**Still working:**")
            preview += "\n\n_Partner add ons are on the way in a follow up message (up to 75 seconds)._"
            if not job["user"].startswith("band:"):
                await ctx.send(job["user"], chat(preview))
        await stage(ctx, key, "emails returned, partners hired: " + ("; ".join(PARTNERS.values()) or "none"))
        for addr, label in PARTNERS.items():
            await ctx.send(addr, chat(f"{job['request']}\n\nContext for your part:\n{job['leads']}"))
        tool_results, tool_failed = await tools.run_all(job["request"], job["leads"])
        jobs = load(ctx)
        if key not in jobs:  # the sweep already shipped it
            return
        job = jobs[key]
        job["tool_results"], job["tool_failed"], job["tools_pending"] = tool_results, tool_failed, False
        if tool_results or tool_failed:
            await stage(ctx, key, f"purchased tools done: {len(tool_results)} ok, {len(tool_failed)} failed")
        if job["waiting"]:
            save(ctx, jobs)
        else:
            await finish(ctx, jobs, key)
    else:
        job["partner_results"][sender] = text
        if job["waiting"] or job.get("tools_pending"):
            save(ctx, jobs)
        else:
            await finish(ctx, jobs, key)


@proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


@agent.on_interval(period=15.0)
async def sweep(ctx: Context):
    """Never leave a customer hanging: ship a partial pack if a hired agent goes quiet."""
    for brief in await band_bridge.new_briefs(ctx.logger):  # briefs posted in the BAND room
        await start_job(ctx, f"band-{brief['id']}", f"band:{brief['from']}", brief["text"])
    jobs = load(ctx)
    for key in [k for k, j in jobs.items() if time.time() - j["at"] > STALE_AFTER]:
        ctx.logger.warning(f"job {key[:8]}: timed out at stage {jobs[key]['stage']}, shipping partial result")
        await finish(ctx, jobs, key)


agent.include(proto, publish_manifest=True)

if __name__ == "__main__":
    print("Lead Finder:", LEAD_FINDER)
    print("Outreach Writer:", OUTREACH_WRITER)
    print("Partners:", PARTNERS or "none yet")
    print("Purchased tools:", list(tools.adapters()) or "none yet")
    print("BAND bridge:", "on" if band_bridge.enabled else "off (no BAND_API_KEY)")
    agent.run()
