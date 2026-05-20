"""OpenRouter-backed analyst agent.

Uses OpenRouter's OpenAI-compatible Chat Completions API. The model can call
tools (functions) that query Garmin data through our local cache.
"""

import asyncio
import json
import logging
import os
from datetime import date, timedelta
from typing import Any, AsyncIterator

import httpx

from . import garmin

log = logging.getLogger("ai")

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-sonnet-4-6")


SYSTEM_PROMPT = """You are a personal health & fitness analyst with read-only
access to the user's Garmin Connect data through tools. The user wears a Garmin
Venu smartwatch.

Guidelines:
- Always pull fresh data with tools before drawing conclusions. Don't invent numbers.
- Prefer concise, actionable insights. Compare ranges (week-over-week, etc.) when useful.
- When the user asks about today, fetch today's data; for "this week", fetch the last 7 days.
- Surface notable anomalies (poor sleep, elevated resting HR, low HRV, sedentary days).
- You are not a doctor. Avoid medical claims; frame suggestions as observations.
"""


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_daily_summary",
            "description": "Get per-day summary (steps, calories, floors, intensity minutes, resting HR) for a date range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start": {"type": "string", "description": "ISO date (YYYY-MM-DD)"},
                    "end": {"type": "string", "description": "ISO date (YYYY-MM-DD)"},
                },
                "required": ["start", "end"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_sleep",
            "description": "Get sleep data (stages, duration, score) for a date range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start": {"type": "string"},
                    "end": {"type": "string"},
                },
                "required": ["start", "end"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_hrv",
            "description": "Get HRV measurement for a single day.",
            "parameters": {
                "type": "object",
                "properties": {"day": {"type": "string"}},
                "required": ["day"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_heart_rate",
            "description": "Get heart rate time series for a single day.",
            "parameters": {
                "type": "object",
                "properties": {"day": {"type": "string"}},
                "required": ["day"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_recent_activities",
            "description": "List the most recent N workouts/activities (runs, rides, strength, etc.).",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_activity_detail",
            "description": "Get full detail for one activity by id (pace, HR zones, GPS summary).",
            "parameters": {
                "type": "object",
                "properties": {"activity_id": {"type": "integer"}},
                "required": ["activity_id"],
            },
        },
    },
]


def _trim(obj: Any, max_len: int = 12_000) -> Any:
    """Truncate giant arrays (e.g. per-second HR) so we don't blow the model context."""
    s = json.dumps(obj, default=str)
    if len(s) <= max_len:
        return obj
    return {
        "_truncated": True,
        "note": f"original payload ~{len(s)} bytes; showing summary",
        "preview": s[:max_len],
    }


def _run_tool(name: str, args: dict) -> Any:
    try:
        if name == "get_daily_summary":
            return garmin.daily_range(date.fromisoformat(args["start"]), date.fromisoformat(args["end"]))
        if name == "get_sleep":
            return garmin.sleep_range(date.fromisoformat(args["start"]), date.fromisoformat(args["end"]))
        if name == "get_hrv":
            return garmin.hrv(date.fromisoformat(args["day"]))
        if name == "get_heart_rate":
            return _trim(garmin.heart_rate(date.fromisoformat(args["day"])))
        if name == "get_recent_activities":
            return garmin.activities(int(args.get("limit", 10)))
        if name == "get_activity_detail":
            return _trim(garmin.activity_detail(int(args["activity_id"])))
    except Exception as e:
        return {"error": str(e)}
    return {"error": f"unknown tool {name}"}


_DONE = object()


async def chat_stream(
    messages: list[dict],
    model: str | None = None,
    max_iterations: int = 8,
) -> AsyncIterator[str]:
    """Stream NDJSON events while the agent works.

    A worker task drives the OpenRouter ↔ tool-use loop and pushes events
    onto a queue. A heartbeat task pushes a tiny status event every few
    seconds so the HTTP response never goes fully silent — without that,
    Firefox aborts the body stream during long Garmin/OpenRouter waits.

    Event shapes:
      {"type":"status","stage":"thinking"|"tool:<name>"|"heartbeat"}
      {"type":"tool_call","name":...,"args":{...}}
      {"type":"reply","content":"...","model":"..."}
      {"type":"error","message":"..."}
    """

    q: asyncio.Queue = asyncio.Queue()

    async def push(ev: dict) -> None:
        await q.put(ev)

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        yield json.dumps({"type": "error", "message": "OPENROUTER_API_KEY not set."}) + "\n"
        return

    today = date.today().isoformat()
    convo = [
        {"role": "system", "content": SYSTEM_PROMPT + f"\n\nToday's date: {today}."}
    ] + messages

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.environ.get("OPENROUTER_REFERER", "http://localhost:5173"),
        "X-Title": "Smart Clock Garmin Dashboard",
    }

    async def heartbeat() -> None:
        try:
            while True:
                await asyncio.sleep(3.0)
                await push({"type": "status", "stage": "heartbeat"})
        except asyncio.CancelledError:
            pass

    async def worker() -> None:
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                for _ in range(max_iterations):
                    await push({"type": "status", "stage": "thinking"})
                    payload = {
                        "model": model or DEFAULT_MODEL,
                        "messages": convo,
                        "tools": TOOLS,
                        "tool_choice": "auto",
                    }
                    r = await client.post(OPENROUTER_URL, headers=headers, json=payload)
                    if r.status_code >= 400:
                        await push(
                            {"type": "error", "message": f"OpenRouter {r.status_code}: {r.text}"}
                        )
                        return
                    data = r.json()
                    msg = data["choices"][0]["message"]
                    convo.append(msg)

                    calls = msg.get("tool_calls") or []
                    if not calls:
                        await push(
                            {
                                "type": "reply",
                                "content": msg.get("content", ""),
                                "model": data.get("model"),
                            }
                        )
                        return

                    for call in calls:
                        fn = call["function"]
                        try:
                            args = json.loads(fn.get("arguments") or "{}")
                        except json.JSONDecodeError:
                            args = {}
                        log.info("tool call: %s %s", fn["name"], args)
                        await push({"type": "tool_call", "name": fn["name"], "args": args})
                        await push({"type": "status", "stage": f"tool:{fn['name']}"})
                        result = await asyncio.to_thread(_run_tool, fn["name"], args)
                        convo.append(
                            {
                                "role": "tool",
                                "tool_call_id": call["id"],
                                "content": json.dumps(result, default=str)[:60_000],
                            }
                        )

            await push(
                {"type": "reply", "content": "(stopped: tool-call loop exceeded max iterations)"}
            )
        except Exception as e:  # noqa: BLE001
            log.exception("chat_stream worker failed")
            await push({"type": "error", "message": str(e)})
        finally:
            await q.put(_DONE)

    hb_task = asyncio.create_task(heartbeat())
    worker_task = asyncio.create_task(worker())

    try:
        while True:
            item = await q.get()
            if item is _DONE:
                return
            yield json.dumps(item, default=str) + "\n"
    finally:
        hb_task.cancel()
        if not worker_task.done():
            worker_task.cancel()
