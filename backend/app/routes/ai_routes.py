from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .. import ai

router = APIRouter(prefix="/api/ai", tags=["ai"])


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]
    model: str | None = None


@router.post("/chat")
async def chat(req: ChatRequest):
    stream = ai.chat_stream(
        [m.model_dump() for m in req.messages], model=req.model
    )
    return StreamingResponse(
        stream,
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )
