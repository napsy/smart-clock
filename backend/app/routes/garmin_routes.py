from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from .. import garmin

router = APIRouter(prefix="/api/garmin", tags=["garmin"])


def _parse(d: str | None, default: date) -> date:
    if not d:
        return default
    try:
        return date.fromisoformat(d)
    except ValueError as e:
        raise HTTPException(400, f"Invalid date '{d}': {e}")


def _ensure_login():
    try:
        garmin.get_client()
    except garmin.NeedsLoginError as e:
        raise HTTPException(401, str(e))


class LoginBody(BaseModel):
    email: str | None = None
    password: str | None = None


class MfaBody(BaseModel):
    code: str


@router.get("/status")
def status():
    return {"connected": garmin.is_logged_in()}


@router.post("/login")
def login(body: LoginBody | None = None):
    body = body or LoginBody()
    try:
        return garmin.start_login(body.email, body.password)
    except Exception as e:
        raise HTTPException(400, str(e))


@router.post("/login/mfa")
def login_mfa(body: MfaBody):
    try:
        return garmin.submit_mfa(body.code)
    except Exception as e:
        raise HTTPException(400, str(e))


@router.post("/logout")
def logout():
    garmin.logout()
    return {"status": "ok"}


@router.get("/daily")
def daily(
    start: str | None = Query(None),
    end: str | None = Query(None),
):
    today = date.today()
    s = _parse(start, today - timedelta(days=6))
    e = _parse(end, today)
    if s > e:
        raise HTTPException(400, "start must be <= end")
    return garmin.daily_range(s, e)


@router.get("/heart-rate")
def heart_rate(day: str | None = Query(None)):
    d = _parse(day, date.today())
    return garmin.heart_rate(d)


@router.get("/hrv")
def hrv(day: str | None = Query(None)):
    d = _parse(day, date.today())
    return garmin.hrv(d)


@router.get("/sleep")
def sleep(
    start: str | None = Query(None),
    end: str | None = Query(None),
):
    today = date.today()
    s = _parse(start, today - timedelta(days=6))
    e = _parse(end, today)
    return garmin.sleep_range(s, e)


@router.get("/sleep/day")
def sleep_day(day: str | None = Query(None)):
    d = _parse(day, date.today())
    return garmin.sleep(d)


@router.get("/stress")
def stress(day: str | None = Query(None)):
    d = _parse(day, date.today())
    return garmin.stress(d)


@router.get("/body-battery")
def body_battery(day: str | None = Query(None)):
    d = _parse(day, date.today())
    return garmin.body_battery(d)


@router.get("/activities")
def activities(limit: int = Query(25, ge=1, le=200)):
    return garmin.activities(limit)


@router.get("/activities/{activity_id}")
def activity_detail(activity_id: int):
    return garmin.activity_detail(activity_id)
