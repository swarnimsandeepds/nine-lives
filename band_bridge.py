"""BAND bridge: mirror every broker job stage into a BAND shared room, and accept briefs posted there.

Optional. With no BAND_API_KEY the broker runs exactly as before and every call here is a no-op.
Uses BAND's Agent REST API (https://docs.band.ai): X-API-Key auth, chats and messages endpoints.
"""
import asyncio
import json
import os
import re
import urllib.request

from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ.get("BAND_API_KEY", "").strip()
BASE = os.environ.get("BAND_BASE_URL", "https://api.band.ai/api/v1/agent").rstrip("/")
CHAT_ID = os.environ.get("BAND_CHAT_ID", "").strip()
MENTION = os.environ.get("BAND_MENTION", "").strip().lstrip("@")  # BAND requires one mention per message

enabled = bool(API_KEY)
_seen: set = set()


def _call(method: str, path: str, body=None, query: str = ""):
    req = urllib.request.Request(
        f"{BASE}{path}{query}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"X-API-Key": API_KEY, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read().decode()
        return json.loads(raw) if raw else {}


def _ensure_chat() -> str:
    global CHAT_ID
    if not CHAT_ID:
        CHAT_ID = _call("POST", "/chats", {"chat": {"title": "Nine Lives outbound desk"}})["data"]["id"]
        if MENTION:  # BAND only accepts mentions of room members, so invite the person we report to
            peers = _call("GET", "/peers").get("data", [])
            for peer in peers:
                if peer.get("handle") == MENTION:
                    _call("POST", f"/chats/{CHAT_ID}/participants", {"participant": {"participant_id": peer["id"]}})
    return CHAT_ID


def _post(text: str) -> None:
    chat_id = _ensure_chat()
    msg = {"content": f"@{MENTION} {text}" if MENTION else text}
    if MENTION:
        msg["mentions"] = [{"handle": MENTION}]
    _call("POST", f"/chats/{chat_id}/messages", {"message": msg})


def _poll() -> list:
    chat_id = _ensure_chat()
    data = _call("GET", f"/chats/{chat_id}/messages", query="?status=pending&sort_order=asc&limit=20").get("data", [])
    briefs = []
    for m in data:
        if m["id"] in _seen:
            continue
        _seen.add(m["id"])
        try:
            _call("POST", f"/chats/{chat_id}/messages/{m['id']}/processed", {})
        except Exception:
            pass
        text = re.sub(r"@\[\[[^\]]*\]\]|@[\w./-]+", "", m.get("content") or "").strip()  # drop @mentions of the broker
        if text and m.get("sender_type") != "Agent":
            briefs.append({"id": m["id"], "text": text, "from": m.get("sender_name", "BAND user")})
    return briefs


async def post_stage(text: str, logger=None) -> None:
    """Post a job stage to the BAND room. Never raises, never blocks the job."""
    if not enabled:
        return
    try:
        await asyncio.to_thread(_post, text[:3500])
    except Exception as exc:
        if logger:
            logger.warning(f"BAND post skipped: {exc}")


async def new_briefs(logger=None) -> list:
    """Briefs people posted in the BAND room since the last poll. Empty list on any error."""
    if not enabled:
        return []
    try:
        return await asyncio.to_thread(_poll)
    except Exception as exc:
        if logger:
            logger.warning(f"BAND poll skipped: {exc}")
        return []
