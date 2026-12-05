"""Database-backed conversation history and the last displayed comparison."""
import json
from contextlib import closing

from app.chat_sessions import ensure_active, index_saved_turn, write_transaction
from app.database.connection import get_connection

MAX_CONTEXT_MESSAGES = 12


def new_empty_preferences():
    return dict(category=None, min_price=None, max_price=None, brands=[], priorities=[],
                required=[], needs_text=None)


def _select_session(db, session_id):
    row = db.execute("SELECT state FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
    return json.loads(row["state"]) if row else {
        "history": [], "preferences": new_empty_preferences(), "turns": [], "product_ids": [],
    }


def get_session(session_id):
    with closing(get_connection()) as db:
        return _select_session(db, session_id)


def visible_answer(result):
    if result.get("presentation") == "text":
        return {**result, "products": [], "comparison": None}
    return result


def save_turn(session_id, user_message, result, *, owner=None, preserve_product_scope=False):
    with write_transaction() as db:
        ensure_active(db, session_id)
        session = _select_session(db, session_id)
        session["history"] = (session["history"] + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": result["reply"]},
        ])[-MAX_CONTEXT_MESSAGES:]
        saved_answer = visible_answer(result)
        if result.get("external_search", {}).get("status") == "results":
            # External offers and tracked links expire; never persist them as catalog facts.
            saved_answer = {**saved_answer, "external_search": {
                "status": "expired", "model": result["external_search"]["model"],
            }}
        session["turns"].append({"message": user_message, "answer": saved_answer})
        session["preferences"] = result["preferences"]
        if not preserve_product_scope and result["products"] and result["intent"] in ("compare", "recommend"):
            session["product_ids"] = [p["id"] for p in result["products"]]
        db.execute("""INSERT INTO chat_sessions (id, state) VALUES (?, ?)
                      ON CONFLICT(id) DO UPDATE SET state=excluded.state""",
                   (session_id, json.dumps(session, ensure_ascii=False)))
        if owner:
            index_saved_turn(db, session_id, *owner, session["turns"][0]["message"])


def clear_all_sessions():
    with closing(get_connection()) as db, db:
        db.execute("DELETE FROM chat_sessions")
        db.execute("DELETE FROM chat_session_index")
