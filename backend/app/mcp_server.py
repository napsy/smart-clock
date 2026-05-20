"""MCP server exposing the same Garmin tools the AI analyst uses.

Mounted on the FastAPI app at /mcp via streamable-http transport, so it can
be consumed by any MCP-compatible client (Claude Desktop, Open WebUI through
mcpo, Cursor, etc.).
"""

from datetime import date
from typing import Any

from mcp.server.fastmcp import FastMCP

from . import garmin

mcp = FastMCP(
    "smart-clock-garmin",
    stateless_http=True,
    # The mounted app handles its endpoint at "/" internally so when we
    # mount it at /mcp in the FastAPI app the public URL is /mcp (and /mcp/).
    streamable_http_path="/",
)


@mcp.tool()
def get_daily_summary(start: str, end: str) -> list[dict[str, Any]]:
    """Per-day Garmin summaries (steps, calories, floors, resting HR, intensity
    minutes) for an inclusive ISO date range (YYYY-MM-DD)."""
    return garmin.daily_range(date.fromisoformat(start), date.fromisoformat(end))


@mcp.tool()
def get_sleep(start: str, end: str) -> list[dict[str, Any]]:
    """Sleep stages, total duration, and sleep score for an inclusive date range."""
    return garmin.sleep_range(date.fromisoformat(start), date.fromisoformat(end))


@mcp.tool()
def get_hrv(day: str) -> dict[str, Any]:
    """HRV measurement for a single ISO date."""
    return garmin.hrv(date.fromisoformat(day))


@mcp.tool()
def get_heart_rate(day: str) -> dict[str, Any]:
    """Heart rate time series for a single ISO date."""
    return garmin.heart_rate(date.fromisoformat(day))


@mcp.tool()
def get_stress(day: str) -> dict[str, Any]:
    """Stress score timeline for a single ISO date."""
    return garmin.stress(date.fromisoformat(day))


@mcp.tool()
def get_body_battery(day: str) -> Any:
    """Garmin Body Battery for a single ISO date."""
    return garmin.body_battery(date.fromisoformat(day))


@mcp.tool()
def get_recent_activities(limit: int = 10) -> list[dict[str, Any]]:
    """List the most recent workouts/activities (runs, rides, strength, ...)."""
    return garmin.activities(limit)


@mcp.tool()
def get_activity_detail(activity_id: int) -> dict[str, Any]:
    """Full details for a single activity by its id."""
    return garmin.activity_detail(activity_id)
