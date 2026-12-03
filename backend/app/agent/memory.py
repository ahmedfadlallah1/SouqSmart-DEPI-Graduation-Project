# Conversation memory: what was said so far and which preferences the user has given.
# It lives in the server's RAM, so it is lost when the server restarts.
# That is fine for this project. A real production system would store it in a database.

MAX_SESSIONS = 1000        # when full, the oldest conversation is forgotten
MAX_HISTORY_MESSAGES = 10  # we only keep the latest messages

_sessions = {}


def new_empty_preferences():
    return {"category": None, "max_price": None, "brands": [], "priorities": [], "needs_text": None}


def get_session(session_id):
    """Return the saved conversation, creating an empty one the first time."""
    if session_id not in _sessions:
        if len(_sessions) >= MAX_SESSIONS:
            oldest_id = next(iter(_sessions))
            del _sessions[oldest_id]
        _sessions[session_id] = {"history": [], "preferences": new_empty_preferences()}
    return _sessions[session_id]


def save_turn(session_id, user_message, reply, preferences):
    """Remember one question and answer, and the updated preferences."""
    session = get_session(session_id)
    session["history"].append({"role": "user", "content": user_message})
    session["history"].append({"role": "assistant", "content": reply})
    session["history"] = session["history"][-MAX_HISTORY_MESSAGES:]
    session["preferences"] = preferences


def clear_all_sessions():
    _sessions.clear()
