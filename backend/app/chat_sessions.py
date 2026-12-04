"""Account-scoped metadata for the persisted conversations."""
import hashlib
import json
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone

from app.database.connection import get_connection


class DeletedChatSession(Exception):
    pass


def scoped_id(owner_sub, public_id):
    # This is the existing storage key. Keep it so old turns remain accessible.
    return hashlib.sha256(f"{owner_sub}:{public_id}".encode()).hexdigest()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def safe_legacy_date(value):
    if value:
        try:
            date = datetime.fromisoformat(value)
            if date.tzinfo and date <= datetime.now(timezone.utc) + timedelta(minutes=1):
                return date.astimezone(timezone.utc).isoformat(timespec="milliseconds")
        except (ValueError, OverflowError):
            pass
    # Old sessions lacking usable timestamps stay below recent activity.
    return "1970-01-01T00:00:00.000+00:00"


@contextmanager
def write_transaction():
    with closing(get_connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        yield db


def summary(row):
    return {"id": row["public_id"], "title": row["title"],
            "label": row["title"] or row["first_label"],
            "pinned": bool(row["pinned"]), "archived": bool(row["archived"]),
            "updated_at": row["updated_at"]}


def _owned_row(db, owner_sub, public_id):
    return db.execute("SELECT * FROM chat_session_index WHERE owner_sub = ? AND public_id = ?",
                      (owner_sub, public_id)).fetchone()


def _list(db, owner_sub):
    rows = db.execute(
        """SELECT * FROM chat_session_index WHERE owner_sub = ? AND deleted = 0
           ORDER BY pinned DESC, updated_at DESC, public_id""",
        (owner_sub,),
    )
    return {"items": [summary(row) for row in rows]}


def list_sessions(owner_sub):
    with closing(get_connection()) as db:
        return _list(db, owner_sub)


def adopt_legacy(db, owner_sub, public_id, legacy_label=None, updated_at=None):
    if index_row := _owned_row(db, owner_sub, public_id):
        return index_row
    key = scoped_id(owner_sub, public_id)
    row = db.execute("SELECT state FROM chat_sessions WHERE id = ?", (key,)).fetchone()
    turns = json.loads(row["state"]).get("turns", []) if row else []
    if not turns:
        return None
    canonical_label = " ".join(turns[0]["message"].split())
    label = " ".join((legacy_label or "").split()) or canonical_label
    db.execute(
        """INSERT INTO chat_session_index (scoped_id, owner_sub, public_id, first_label, updated_at)
           VALUES (?, ?, ?, ?, ?)""",
        (key, owner_sub, public_id, label[:120], safe_legacy_date(updated_at)),
    )
    return _owned_row(db, owner_sub, public_id)


def import_legacy(owner_sub, items):
    with write_transaction() as db:
        for item in items:
            adopt_legacy(db, owner_sub, item.id, item.label, item.updated_at)
        return _list(db, owner_sub)


def patch_session(owner_sub, public_id, changes):
    with write_transaction() as db:
        row = adopt_legacy(db, owner_sub, public_id)
        if not row or row["deleted"]:
            return None
        # Metadata edits must not reorder chats by their activity date.
        db.execute(
            """UPDATE chat_session_index SET title = ?, pinned = ?, archived = ?
               WHERE owner_sub = ? AND public_id = ?""",
            (changes.get("title", row["title"]), changes.get("pinned", row["pinned"]),
             changes.get("archived", row["archived"]), owner_sub, public_id),
        )
        return summary(_owned_row(db, owner_sub, public_id))


def delete_session(owner_sub, public_id):
    key = scoped_id(owner_sub, public_id)
    with write_transaction() as db:
        db.execute(
            """INSERT INTO chat_session_index
                 (scoped_id, owner_sub, public_id, first_label, updated_at, deleted)
               VALUES (?, ?, ?, '', ?, 1)
               ON CONFLICT(owner_sub, public_id) DO UPDATE
                 SET first_label = '', title = NULL, pinned = 0, archived = 0,
                     updated_at = excluded.updated_at, deleted = 1""",
            (key, owner_sub, public_id, now_iso()),
        )
        db.execute("DELETE FROM chat_sessions WHERE id = ?", (key,))


def ensure_active(db, key):
    if db.execute("SELECT 1 FROM chat_session_index WHERE scoped_id = ? AND deleted = 1",
                  (key,)).fetchone():
        raise DeletedChatSession


def assert_active(key):
    with closing(get_connection()) as db:
        ensure_active(db, key)


def index_saved_turn(db, key, owner_sub, public_id, first_message):
    db.execute(
        """INSERT INTO chat_session_index (scoped_id, owner_sub, public_id, first_label, updated_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(owner_sub, public_id) DO UPDATE SET updated_at = excluded.updated_at""",
        (key, owner_sub, public_id, " ".join(first_message.split())[:120], now_iso()),
    )
