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
    if "market_follow_up" in result or "market_targets" in result:
        result = {key: value for key, value in result.items() if key not in {"market_follow_up", "market_targets"}}
    if result.get("presentation") == "text":
        return {**result, "products": [], "comparison": None}
    return result


def save_turn(session_id, user_message, result, *, owner=None, preserve_product_scope=False):
    with write_transaction() as db:
        ensure_active(db, session_id)
        session = _select_session(db, session_id)
        saved_answer = dict(visible_answer(result))
        if result.get("market_follow_up"):
            # Do not turn ephemeral market conversation details into durable data.
            rtl = any("\u0600" <= ch <= "\u06ff" for ch in user_message)
            saved_answer = {**saved_answer, "market_follow_up": True,
                            "market_targets": result.get("market_targets", []), "reply": (
                "تفاصيل العرض الخارجي السابق مش محفوظة هنا. اسأل تاني عشان تراجعه."
                if rtl else "Earlier external offer details aren't saved here. Ask again to check them."
            )}
        def expire(search):
            if search.get("status") == "results":
                return {"status": "expired", "model": search["model"],
                        "target": search.get("target") or " · ".join(
                            p for p in (search.get("model"), search.get("variant")) if p)}
            return search
        if result.get("external_search"):
            saved_answer["external_search"] = expire(result["external_search"])
        if result.get("external_searches"):
            saved_answer["external_searches"] = [expire(s) for s in result["external_searches"]]
        session["history"] = (session["history"] + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": saved_answer["reply"]},
        ])[-MAX_CONTEXT_MESSAGES:]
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
