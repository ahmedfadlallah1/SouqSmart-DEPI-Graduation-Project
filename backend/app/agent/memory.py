"""Database-backed conversation history and the last displayed comparison."""
import json
from contextlib import closing

from app.database.connection import get_connection

MAX_CONTEXT_MESSAGES = 12


def new_empty_preferences():
    return dict(category=None, min_price=None, max_price=None, brands=[], priorities=[],
                required=[], needs_text=None)


def get_session(session_id):
    with closing(get_connection()) as db:
        row = db.execute("SELECT state FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
    return json.loads(row["state"]) if row else {
        "history": [], "preferences": new_empty_preferences(), "turns": [], "product_ids": [],
    }


def visible_answer(result):
    if result.get("presentation") == "text":
        return {**result, "products": [], "comparison": None}
    return result


def save_turn(session_id, user_message, result):
    session = get_session(session_id)
    session["history"] = (session["history"] + [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": result["reply"]},
    ])[-MAX_CONTEXT_MESSAGES:]
    session["turns"].append({"message": user_message, "answer": visible_answer(result)})
    session["preferences"] = result["preferences"]
    if result["products"] and result["intent"] in ("compare", "recommend"):
        session["product_ids"] = [p["id"] for p in result["products"]]
    with closing(get_connection()) as db, db:
        db.execute("""INSERT INTO chat_sessions (id, state) VALUES (?, ?)
                      ON CONFLICT(id) DO UPDATE SET state=excluded.state""",
                   (session_id, json.dumps(session, ensure_ascii=False)))


def clear_all_sessions():
    with closing(get_connection()) as db, db:
        db.execute("DELETE FROM chat_sessions")
