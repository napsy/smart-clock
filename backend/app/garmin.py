"""Wrapper around the unofficial `garminconnect` library.

Sessions are persisted to disk via garth so MFA is only required once.
"""

import logging
import os
import queue
import threading
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import garth
from garminconnect import (
    Garmin,
    GarminConnectAuthenticationError,
    GarminConnectConnectionError,
    GarminConnectTooManyRequestsError,
)

from . import db

log = logging.getLogger("garmin")

TOKENSTORE = Path(__file__).resolve().parent.parent / "data" / "garth"
TOKENSTORE.mkdir(parents=True, exist_ok=True)

class NeedsLoginError(RuntimeError):
    """Raised when no valid Garmin session is available."""


class NeedsMfaError(RuntimeError):
    """Raised while an interactive MFA login is mid-flight."""


_client: Garmin | None = None
_lock = threading.Lock()

# Holds the partial client + MFA state between /login and /login/mfa.
_pending_mfa: dict[str, Any] | None = None


def _creds() -> tuple[str, str] | tuple[None, None]:
    return os.environ.get("GARMIN_EMAIL"), os.environ.get("GARMIN_PASSWORD")


def _save_tokens(client: Garmin) -> None:
    """Persist garth tokens to disk across garth versions."""
    path = str(TOKENSTORE)
    if hasattr(client.garth, "dump"):
        client.garth.dump(path)
    elif hasattr(garth, "save"):
        garth.save(path)
    else:
        raise RuntimeError("garth has no way to save tokens (no dump/save)")


def _try_token_login() -> Garmin | None:
    """Try to log in using only the stored garth token. Never triggers MFA."""
    files = list(TOKENSTORE.glob("*token*"))
    if not files:
        log.info("No stored Garmin token at %s", TOKENSTORE)
        return None
    log.info("Attempting Garmin token resume from %s (%d files)", TOKENSTORE, len(files))

    # Module-level resume loads tokens into the global `garth.client` singleton.
    try:
        if hasattr(garth, "resume"):
            garth.resume(str(TOKENSTORE))
        else:
            raise RuntimeError("garth has no module-level resume()")
    except Exception:
        log.exception("garth.resume() failed — stored token unusable")
        return None

    global_garth = getattr(garth, "client", None)
    if not getattr(global_garth, "oauth1_token", None):
        log.warning("garth.resume succeeded but oauth1_token is missing")
        return None

    email, password = _creds()
    client = Garmin(email=email or "", password=password or "")

    # In some garminconnect versions `Garmin().garth` is a *new* Client instance
    # that doesn't share state with the just-resumed global. Make sure our
    # wrapper's client has the loaded tokens — otherwise live API calls fail
    # with "OAuth1 token is required for API requests".
    if client.garth is not global_garth:
        try:
            client.garth.oauth1_token = global_garth.oauth1_token
            client.garth.oauth2_token = global_garth.oauth2_token
            for attr in ("username", "profile"):
                if hasattr(global_garth, attr):
                    setattr(client.garth, attr, getattr(global_garth, attr))
        except Exception:  # noqa: BLE001
            log.warning("Falling back to replacing client.garth with the global garth client")
            client.garth = global_garth

    # Best-effort: surface display name if available.
    profile = getattr(global_garth, "profile", None)
    if isinstance(profile, dict):
        client.display_name = profile.get("displayName")
        client.full_name = profile.get("fullName")

    log.info("Resumed Garmin session from %s", TOKENSTORE)
    return client


def get_client() -> Garmin:
    """Return a logged-in client, or raise NeedsLoginError."""
    global _client
    with _lock:
        if _client is None:
            _client = _try_token_login()
        if _client is None:
            raise NeedsLoginError(
                "Garmin not logged in. POST /api/garmin/login to start."
            )
        return _client


def start_login(email: str | None = None, password: str | None = None) -> dict:
    """Begin a login.

    Runs `client.login()` in a worker thread. If Garmin needs MFA, the library
    calls our `prompt_mfa` callback, which blocks on a queue. We return
    {"status": "needs_mfa"} immediately so the frontend can collect the code,
    then `submit_mfa` drops it onto the queue to let the worker finish.
    """
    global _client, _pending_mfa

    env_email, env_password = _creds()
    email = email or env_email
    password = password or env_password
    if not email or not password:
        raise RuntimeError("Email and password required.")

    code_q: queue.Queue[str] = queue.Queue(maxsize=1)
    result_box: dict[str, Any] = {}

    def prompt_mfa() -> str:
        return code_q.get(timeout=600)

    def worker() -> None:
        try:
            client = Garmin(email=email, password=password, prompt_mfa=prompt_mfa)
            client.login()
            _save_tokens(client)
            result_box["client"] = client
        except Exception as e:  # noqa: BLE001
            log.warning("Garmin login worker failed: %s", e)
            result_box["error"] = e

    t = threading.Thread(target=worker, daemon=True)
    t.start()

    # Give it a moment to finish without MFA (cached creds, rare for Garmin now).
    t.join(timeout=4.0)

    if not t.is_alive():
        if "error" in result_box:
            raise result_box["error"]
        with _lock:
            _client = result_box["client"]
            _pending_mfa = None
        return {"status": "ok"}

    # Still running → presumed blocked in prompt_mfa waiting for a code.
    with _lock:
        _pending_mfa = {"queue": code_q, "thread": t, "result": result_box}
    return {"status": "needs_mfa"}


def submit_mfa(code: str) -> dict:
    """Hand the emailed code to the waiting login worker."""
    global _client, _pending_mfa

    with _lock:
        pending = _pending_mfa

    if not pending:
        raise RuntimeError("No login in progress. Call /login first.")

    pending["queue"].put(code.strip())
    pending["thread"].join(timeout=60)
    if pending["thread"].is_alive():
        raise RuntimeError("Garmin login timed out while verifying the code.")

    result = pending["result"]
    if "error" in result:
        with _lock:
            _pending_mfa = None
        raise result["error"]

    with _lock:
        _client = result["client"]
        _pending_mfa = None
    return {"status": "ok"}


def logout() -> None:
    """Clear the in-memory client and delete the stored token."""
    global _client, _pending_mfa
    with _lock:
        _client = None
        _pending_mfa = None
    for p in TOKENSTORE.glob("*"):
        try:
            p.unlink()
        except OSError:
            pass


def is_logged_in() -> bool:
    try:
        get_client()
        return True
    except Exception:
        return False


def _safe(call, *args, **kwargs):
    try:
        return call(*args, **kwargs)
    except (
        GarminConnectAuthenticationError,
        GarminConnectConnectionError,
        GarminConnectTooManyRequestsError,
    ) as e:
        log.warning("Garmin call failed: %s", e)
        raise


# ---------- Cached fetchers ------------------------------------------------

DAY_TTL = 60 * 30  # 30 minutes for "today"; older days are immutable enough
HISTORICAL_TTL = 60 * 60 * 24  # 1 day


def _ttl_for(d: date) -> int:
    return DAY_TTL if d >= date.today() else HISTORICAL_TTL


def _cached(key: str, ttl: int, producer):
    hit = db.get_cached(key, ttl)
    if hit is not None:
        return hit
    value = producer()
    db.set_cached(key, value)
    return value


def daily_stats(day: date) -> dict[str, Any]:
    return _cached(
        f"daily:{day.isoformat()}",
        _ttl_for(day),
        lambda: _safe(get_client().get_stats_and_body, day.isoformat()),
    )


def heart_rate(day: date) -> dict[str, Any]:
    return _cached(
        f"hr:{day.isoformat()}",
        _ttl_for(day),
        lambda: _safe(get_client().get_heart_rates, day.isoformat()),
    )


def hrv(day: date) -> dict[str, Any]:
    return _cached(
        f"hrv:{day.isoformat()}",
        _ttl_for(day),
        lambda: _safe(get_client().get_hrv_data, day.isoformat()),
    )


def sleep(day: date) -> dict[str, Any]:
    return _cached(
        f"sleep:{day.isoformat()}",
        _ttl_for(day),
        lambda: _safe(get_client().get_sleep_data, day.isoformat()),
    )


def stress(day: date) -> dict[str, Any]:
    return _cached(
        f"stress:{day.isoformat()}",
        _ttl_for(day),
        lambda: _safe(get_client().get_stress_data, day.isoformat()),
    )


def body_battery(day: date) -> Any:
    return _cached(
        f"bb:{day.isoformat()}",
        _ttl_for(day),
        lambda: _safe(get_client().get_body_battery, day.isoformat()),
    )


def activities(limit: int = 25) -> list[dict[str, Any]]:
    # Don't cache too aggressively — list of recent activities changes.
    return _cached(
        f"activities:{limit}",
        60 * 15,
        lambda: _safe(get_client().get_activities, 0, limit),
    )


def activity_detail(activity_id: int | str) -> dict[str, Any]:
    return _cached(
        f"activity:{activity_id}",
        HISTORICAL_TTL,
        lambda: _safe(get_client().get_activity, activity_id),
    )


# ---------- Range helpers --------------------------------------------------

def _date_range(start: date, end: date):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


def daily_range(start: date, end: date) -> list[dict[str, Any]]:
    out = []
    for d in _date_range(start, end):
        try:
            s = daily_stats(d)
            s["calendarDate"] = d.isoformat()
            out.append(s)
        except Exception as e:
            log.warning("daily_stats(%s) failed: %s", d, e)
    return out


def sleep_range(start: date, end: date) -> list[dict[str, Any]]:
    out = []
    for d in _date_range(start, end):
        try:
            entry = sleep(d) or {}
            entry["calendarDate"] = d.isoformat()
            out.append(entry)
        except Exception as e:
            log.warning("sleep(%s) failed: %s", d, e)
    return out
