import re
import sqlite3
from pathlib import Path

from app.config import settings


def init_db() -> None:
    conn = sqlite3.connect(settings.DB_PATH)
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS wiki_fts
        USING fts5(title, wiki_path, source_path, content)
        """
    )
    conn.close()


def rebuild_index() -> int:
    wiki_dir = settings.WIKI_PATH
    if not wiki_dir.exists():
        return 0

    conn = sqlite3.connect(settings.DB_PATH)
    conn.execute("DROP TABLE IF EXISTS wiki_fts")
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS wiki_fts
        USING fts5(title, wiki_path, source_path, content)
        """
    )

    count = 0
    for md_file in wiki_dir.glob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        title = _extract_title(content, md_file)
        source_path = _extract_source_path(content)

        conn.execute(
            "INSERT INTO wiki_fts (title, wiki_path, source_path, content) VALUES (?, ?, ?, ?)",
            (title, md_file.name, source_path, content),
        )
        count += 1

    conn.commit()
    conn.close()
    return count


def search(query: str, top_k: int = 5) -> list[dict]:
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row

    safe_query = _sanitize_query(query)
    rows = conn.execute(
        """
        SELECT title, wiki_path, source_path,
               snippet(wiki_fts, 3, '...', '...', '...', 64) as snippet
        FROM wiki_fts
        WHERE wiki_fts MATCH ?
        ORDER BY rank
        LIMIT ?
        """,
        (safe_query, top_k),
    ).fetchall()

    conn.close()

    return [
        {
            "title": row["title"],
            "source_path": row["source_path"],
            "wiki_path": row["wiki_path"],
            "snippet": row["snippet"],
        }
        for row in rows
    ]


def get_page(wiki_path: str) -> str | None:
    wiki_file = settings.WIKI_PATH / wiki_path
    if not wiki_file.exists():
        return None
    return wiki_file.read_text(encoding="utf-8")


def _extract_title(content: str, path: Path) -> str:
    match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
    if match:
        return match.group(1).strip()
    return path.stem


def _extract_source_path(content: str) -> str:
    match = re.search(r"source_path:\s*(.+)", content)
    if match:
        return match.group(1).strip()
    return ""


def _sanitize_query(query: str) -> str:
    cleaned = re.sub(r'[^\w\u4e00-\u9fff\s]', ' ', query)
    cleaned = cleaned.strip()
    if not cleaned:
        return '""'
    words = cleaned.split()
    return " OR ".join(words)
