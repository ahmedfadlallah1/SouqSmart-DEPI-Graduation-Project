import hashlib
import logging
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.agent.agent import answer_message
from app.agent.llm import LLMNotConfiguredError
from app.agent.memory import get_session, visible_answer
from app.auth import current_user
from app.monitoring import log_request
from app.observability import chat_trace

logger = logging.getLogger(__name__)
router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=500)


def milliseconds_since(start_time):
    return round((time.perf_counter() - start_time) * 1000, 1)


def scoped_session(user, session_id):
    return hashlib.sha256(f"{user['sub']}:{session_id}".encode()).hexdigest()


@router.get("/chat/{session_id}")
def chat_history(session_id: str, user=Depends(current_user)):
    if not 1 <= len(session_id) <= 100:
        raise HTTPException(status_code=400, detail="Invalid session id.")
    return {"turns": get_session(scoped_session(user, session_id))["turns"]}


@router.post("/chat")
def chat(request: ChatRequest, user=Depends(current_user)):
    start_time = time.perf_counter()
    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="The message must not be empty.")

    with chat_trace(user, request.session_id, message) as trace:
        try:
            result, came_from_cache = answer_message(scoped_session(user, request.session_id), message)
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
                output=result["reply"],
                metadata={
                    "cached": came_from_cache,
                    "response_time_ms": response_time_ms,
                    "product_count": len(result["products"]),
                    "category": category,
                },
            )

        return {**visible_answer(result), "cached": came_from_cache, "response_time_ms": response_time_ms}
