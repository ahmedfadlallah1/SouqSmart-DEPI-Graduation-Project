import asyncio
import json
import logging
import time

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from app.agent.agent import answer_message
from app.agent.llm import LLMNotConfiguredError
from app.agent.memory import get_session, visible_answer
from app.auth import current_user
from app import chat_sessions as sessions
from app.monitoring import log_request
from app.observability import chat_trace

logger = logging.getLogger(__name__)
router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=500)


class SessionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=120)
    pinned: StrictBool | None = None
    archived: StrictBool | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value):
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("A title cannot be empty.")
        return cleaned

    @field_validator("pinned", "archived")
    @classmethod
    def require_boolean(cls, value):
        if value is None:
            raise ValueError("A boolean is required.")
        return value


class LegacySession(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=100)
    label: str | None = Field(default=None, max_length=400)
    updated_at: str | None = Field(default=None, max_length=50)


class LegacySessionImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[LegacySession] = Field(max_length=200)


def milliseconds_since(start_time):
    return round((time.perf_counter() - start_time) * 1000, 1)


def scoped_session(user, session_id):
    return sessions.scoped_id(user["sub"], session_id)


def _check_session_id(session_id):
    if not 1 <= len(session_id) <= 100:
        raise HTTPException(status_code=400, detail="Invalid session id.")


def _private(response):
    response.headers["Cache-Control"] = "private, no-store"


# Register this before the existing dynamic chat history route.
@router.get("/chat/sessions")
def get_sessions(response: Response, user=Depends(current_user)):
    _private(response)
    return sessions.list_sessions(user["sub"])


@router.post("/chat/sessions/import")
def import_sessions(request: LegacySessionImport, response: Response, user=Depends(current_user)):
    _private(response)
    return sessions.import_legacy(user["sub"], request.items)


@router.patch("/chat/sessions/{session_id}")
def update_session(session_id: str, request: SessionPatch, response: Response, user=Depends(current_user)):
    _check_session_id(session_id)
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one field is required.")
    result = sessions.patch_session(user["sub"], session_id, changes)
    if result is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    _private(response)
    return result


@router.delete("/chat/sessions/{session_id}", status_code=204)
def remove_session(session_id: str, user=Depends(current_user)):
    _check_session_id(session_id)
    sessions.delete_session(user["sub"], session_id)
    return Response(status_code=204, headers={"Cache-Control": "private, no-store"})


@router.get("/chat/{session_id}")
def chat_history(session_id: str, response: Response, user=Depends(current_user)):
    _check_session_id(session_id)
    _private(response)
    turns = get_session(scoped_session(user, session_id))["turns"]
    return {"turns": [{**turn, "answer": visible_answer(turn["answer"])} for turn in turns]}


@router.post("/chat")
def chat(request: ChatRequest, user=Depends(current_user)):
    return _answer(request, user)


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest, user=Depends(current_user)):
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="The message must not be empty.")

    async def events():
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()

        def run():
            reported = set()
            def progress(stage):
                # Operational events only: no prompts, replies, credentials, or model reasoning.
                if stage not in reported:
                    reported.add(stage)
                    loop.call_soon_threadsafe(queue.put_nowait, {"type": "progress", "stage": stage})

            try:
                answer = _answer(request, user, progress)
                end = {"type": "answer", "answer": answer}
            except HTTPException as error:
                end = {"type": "error", "detail": error.detail}
            except Exception:
                logger.exception("Chat streaming failed")
                end = {"type": "error", "detail": "Something went wrong. Please try again."}
            loop.call_soon_threadsafe(queue.put_nowait, end)

        worker = asyncio.create_task(run_in_threadpool(run))
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=12)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
                if event["type"] != "progress":
                    break
        finally:
            # The existing atomic history write may already be in flight. Never
            # re-send the same turn after a disconnected or interrupted stream.
            worker.add_done_callback(lambda task: None if task.cancelled() else task.exception())

    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "private, no-store, no-transform",
        "X-Accel-Buffering": "no",
    })


def _answer(request, user, progress=None):
    start_time = time.perf_counter()
    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="The message must not be empty.")

    with chat_trace(user, request.session_id, message) as trace:
        try:
            key = scoped_session(user, request.session_id)
            sessions.assert_active(key)
            options = {"owner": (user["sub"], request.session_id)}
            if progress:
                options["progress"] = progress
            result, came_from_cache = answer_message(key, message, **options)
        except sessions.DeletedChatSession:
            raise HTTPException(status_code=404, detail="Conversation was deleted.")
        except LLMNotConfiguredError:
            log_request(message, None, None, milliseconds_since(start_time), False, [],
                        is_error=True, user=user)
            if trace:
                trace.update(level="ERROR", status_message="AI is not configured")
            raise HTTPException(
                status_code=503,
                detail="The AI service is not configured. Set GROQ_API_KEY and restart the server.",
            )
        except Exception:
            logger.exception("Chat request failed")
            log_request(message, None, None, milliseconds_since(start_time), False, [],
                        is_error=True, user=user)
            if trace:
                trace.update(level="ERROR", status_message="Unexpected chat error")
            raise HTTPException(status_code=500, detail="Something went wrong. Please try again.")

        response_time_ms = milliseconds_since(start_time)
        shown_categories = {p["category"] for p in result["products"]}
        category = (next(iter(shown_categories)) if len(shown_categories) == 1
                    else result["preferences"]["category"])
        compared_names = ([product["name"] for product in result["products"]]
                          if len(result["products"]) >= 2 and result["intent"] == "compare" else [])
        log_request(message, category, result["preferences"]["max_price"],
                    response_time_ms, came_from_cache, compared_names, user=user,
                    operation=result["intent"])

        if trace:
            trace.update(
                output="External offer follow-up" if result.get("market_follow_up") else result["reply"],
                metadata={
                    "cached": came_from_cache,
                    "response_time_ms": response_time_ms,
                    "product_count": len(result["products"]),
                    "category": category,
                },
            )

        return {**visible_answer(result), "cached": came_from_cache, "response_time_ms": response_time_ms}
