"""Shared helpers for the Nine Lives agents."""
import asyncio
import os
from datetime import datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv
from openai import OpenAI
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)
from uagents_core.identity import Identity

load_dotenv()

_client = OpenAI(base_url="https://api.asi1.ai/v1", api_key=os.environ.get("ASI1_API_KEY") or "missing")


def seed(env_name: str) -> str:
    value = os.environ.get(env_name, "").strip()
    if not value:
        raise SystemExit(f"Set {env_name} in .env first (any long random phrase).")
    return value


def address_of(env_name: str) -> str:
    """The agent address that a seed produces, so agents can find each other without copy and paste."""
    return Identity.from_seed(seed(env_name), 0).address


def text_of(msg: ChatMessage) -> str:
    return "\n".join(c.text for c in msg.content if isinstance(c, TextContent)).strip()


def chat(text: str, end: bool = False) -> ChatMessage:
    content = [TextContent(type="text", text=text)]
    if end:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=content)


async def ack(ctx: Context, sender: str, msg: ChatMessage) -> None:
    await ctx.send(
        sender,
        ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id),
    )


async def llm(system: str, user: str, max_tokens: int = 1200) -> str:
    def call() -> str:
        r = _client.chat.completions.create(
            model="asi1",
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=max_tokens,
        )
        return (r.choices[0].message.content or "").strip()

    try:
        return await asyncio.to_thread(call)
    except Exception as exc:  # keep the agent alive and tell the caller what broke
        return f"(model call failed: {exc})"


def make_specialist(name: str, seed_env: str, port: int, system_prompt: str, prepare=None, description: str = "") -> Agent:
    """A single purpose chat agent: usable from ASI:One, sellable on the marketplace, callable by the broker."""
    agent = Agent(name=name, seed=seed(seed_env), port=port, mailbox=True, publish_agent_details=True,
                  description=description or None, readme_path="README.md")
    proto = Protocol(spec=chat_protocol_spec)

    @proto.on_message(ChatMessage)
    async def handle(ctx: Context, sender: str, msg: ChatMessage):
        await ack(ctx, sender, msg)
        text = text_of(msg)
        if not text:
            return
        ctx.logger.info(f"request from {sender[:16]}: {text[:80]}")
        user_text = await prepare(text) if prepare else text
        answer = await llm(system_prompt, user_text, max_tokens=1600)
        await ctx.send(sender, chat(answer, end=True))

    @proto.on_message(ChatAcknowledgement)
    async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    agent.include(proto, publish_manifest=True)
    return agent
