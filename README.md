# Smart Clock — Garmin Venu Dashboard + AI Analyst

A self-hosted dashboard for your Garmin Connect data with an AI analyst powered
by [OpenRouter](https://openrouter.ai/). The analyst can call backend tools to
pull specific Garmin data (daily summaries, sleep, HR, HRV, activities) on
demand, then reason over it.

> ⚠️ Uses the **unofficial** [`garminconnect`](https://github.com/cyberjunky/python-garminconnect)
> library — Garmin Connect has no public API. Use your own account at your own
> risk.

## Stack

- **Backend** — Python 3.12 / FastAPI, `garminconnect`, SQLite cache, OpenRouter
  Chat Completions (OpenAI-compatible) with tool-use.
- **Frontend** — Vite + React + TypeScript + Recharts.
- **Run** — Docker Compose.

## Setup

```bash
cp .env.example .env
# Fill in: GARMIN_EMAIL, GARMIN_PASSWORD, OPENROUTER_API_KEY
docker compose up --build
```

Open <http://localhost:8080>. Backend API at <http://localhost:8000>.

### Garmin MFA

If MFA is enabled on your Garmin account, the **first** login fails inside the
container (no interactive prompt). The simplest workaround:

1. Run `pip install garminconnect garth` locally.
2. `python -c "from garminconnect import Garmin; g=Garmin('email','password'); g.login(); g.garth.dump('./backend/data/garth')"`
3. Enter the MFA code when prompted.
4. `docker compose up` — the container picks up the saved session token.

## Local dev (no Docker)

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Then visit <http://localhost:5173>.

## API

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/api/health` | liveness |
| `GET` | `/api/garmin/status` | Garmin login state |
| `GET` | `/api/garmin/daily?start=&end=` | daily summaries |
| `GET` | `/api/garmin/heart-rate?day=` | per-second HR |
| `GET` | `/api/garmin/hrv?day=` | HRV |
| `GET` | `/api/garmin/sleep?start=&end=` | sleep stages |
| `GET` | `/api/garmin/stress?day=` | stress |
| `GET` | `/api/garmin/body-battery?day=` | body battery |
| `GET` | `/api/garmin/activities?limit=` | recent workouts |
| `GET` | `/api/garmin/activities/{id}` | one workout |
| `POST` | `/api/cache/clear` | wipe local cache |
| `POST` | `/api/ai/chat` | `{ messages, model? }` |

Responses are cached in `backend/data/cache.db` — 30 min for today's data, 24 h
for past days. Click **Refresh** in the UI to clear.

## How the AI agent works

`POST /api/ai/chat` accepts a chat history and forwards it to OpenRouter as
OpenAI-compatible Chat Completions with these tools:

- `get_daily_summary(start, end)`
- `get_sleep(start, end)`
- `get_hrv(day)`
- `get_heart_rate(day)`
- `get_recent_activities(limit)`
- `get_activity_detail(activity_id)`

The model decides when to call them; tool results are looped back into the
conversation. Default model is `anthropic/claude-sonnet-4-6` — change via the
`OPENROUTER_MODEL` env var.

## MCP server (for Open WebUI, Claude Desktop, Cursor, …)

The backend exposes its Garmin tools as an MCP server over streamable-HTTP at
`http://localhost:8000/mcp`. Tools:

- `get_daily_summary(start, end)`
- `get_sleep(start, end)`
- `get_hrv(day)`
- `get_heart_rate(day)`
- `get_stress(day)`
- `get_body_battery(day)`
- `get_recent_activities(limit)`
- `get_activity_detail(activity_id)`

### Open WebUI

Open WebUI consumes MCP via the [`mcpo`](https://github.com/open-webui/mcpo)
proxy that converts MCP to OpenAPI. The compose file includes an `mcpo` service
that translates our MCP server to OpenAPI on **port 8088**.

After `docker compose up`:

1. In Open WebUI: **Settings → Tools → ＋ Add Tool Server**.
2. URL: `http://localhost:8088`  (or `http://<host>:8088` if Open WebUI runs in
   a different container — make sure both can reach each other's network).
3. Save. The Garmin tools appear in any chat where you enable the tool server.

The OpenAPI spec is at `http://localhost:8088/openapi.json` if you want to
sanity-check.

### Claude Desktop / Cursor / other MCP clients

Add this to your MCP config:

```json
{
  "mcpServers": {
    "smart-clock-garmin": {
      "url": "http://localhost:8000/mcp",
      "transport": "streamable-http"
    }
  }
}
```

(Clients that only support stdio can wrap the URL with `mcp-proxy` or similar.)

> Authentication: the MCP endpoint trusts whoever reaches port 8000. Keep it
> bound to localhost (the compose file does) unless you put auth in front.

## Privacy

Everything stays on your machine (or your server). The only outbound calls are:

- Garmin Connect (to fetch your data)
- OpenRouter (only when you send a chat message; only the messages + tool
  results travel)
