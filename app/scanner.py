import hashlib
from pathlib import Path

from app.config import settings


def scan_markdown_files() -> list[dict]:
    repo_path = settings.LOCAL_REPO_PATH
    results = []

    for md_file in repo_path.rglob("*.md"):
        relative = md_file.relative_to(repo_path)
        parts = relative.parts

        if any(part in settings.EXCLUDE_DIRS for part in parts):
            continue

        if settings.INCLUDE_DIRS and parts[0] not in settings.INCLUDE_DIRS:
            continue

        stat = md_file.stat()
        sha256 = _hash_file(md_file)

        results.append(
            {
                "absolute_path": str(md_file),
                "relative_path": str(relative),
                "size": stat.st_size,
                "modified_at": stat.st_mtime,
                "sha256": sha256,
            }
        )

    return results


def _hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()
