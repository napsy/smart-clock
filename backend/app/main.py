import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv()

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

from . import db, garmin
from .mcp_server import mcp as mcp_server
from .routes import ai_routes, garmin_routes

db.init()


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(title="Smart Clock — Garmin Dashboard API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(garmin_routes.router)
app.include_router(ai_routes.router)

# MCP server (streamable HTTP transport). Endpoint: POST /mcp
app.mount("/mcp", mcp_server.streamable_http_app())


@app.exception_handler(garmin.NeedsLoginError)
async def _needs_login(_: Request, exc: garmin.NeedsLoginError):
    return JSONResponse(status_code=401, content={"detail": str(exc), "needs_login": True})


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/cache/clear")
def clear_cache():
    return {"deleted": db.clear()}
