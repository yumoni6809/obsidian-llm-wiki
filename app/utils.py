import json
from pathlib import Path

from app.config import settings


def load_state() -> dict:
    state_path = settings.STATE_PATH
    if not state_path.exists():
        return {}
    with open(state_path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def save_state(state: dict) -> None:
    state_path = settings.STATE_PATH
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def truncate_text(text: str, max_chars: int | None = None) -> str:
    limit = max_chars or settings.MAX_CHARS_PER_FILE
    if len(text) <= limit:
        return text
    return text[:limit]
