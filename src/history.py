import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import PROJECT_ROOT

HISTORY_DIR = PROJECT_ROOT / "data"
HISTORY_FILE = HISTORY_DIR / "blog_sessions.json"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_store() -> dict[str, Any]:
    if not HISTORY_FILE.exists():
        return {"sessions": []}
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"sessions": []}


def _save_store(store: dict[str, Any]) -> None:
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(
        json.dumps(store, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def list_sessions() -> list[dict[str, Any]]:
    store = _load_store()
    sessions = store.get("sessions", [])
    return sorted(sessions, key=lambda s: s.get("updated_at", ""), reverse=True)


def get_session(session_id: str) -> dict[str, Any] | None:
    for session in list_sessions():
        if session.get("id") == session_id:
            return session
    return None


def create_session(
    topic: str = "",
    audience: str = "developers and technical writers",
    tone: str = "professional",
) -> dict[str, Any]:
    now = _now_iso()
    return {
        "id": str(uuid.uuid4()),
        "title": topic.strip() or "New blog",
        "topic": topic,
        "audience": audience,
        "tone": tone,
        "created_at": now,
        "updated_at": now,
        "result": None,
        "saved_path": None,
    }


def upsert_session(session: dict[str, Any]) -> None:
    session["updated_at"] = _now_iso()
    if session.get("topic", "").strip():
        session["title"] = session["topic"].strip()
    store = _load_store()
    sessions = store.get("sessions", [])
    updated = False
    for index, existing in enumerate(sessions):
        if existing.get("id") == session.get("id"):
            sessions[index] = session
            updated = True
            break
    if not updated:
        sessions.append(session)
    store["sessions"] = sessions
    _save_store(store)


def delete_session(session_id: str) -> None:
    store = _load_store()
    store["sessions"] = [s for s in store.get("sessions", []) if s.get("id") != session_id]
    _save_store(store)
