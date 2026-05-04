import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Settings:
    GITHUB_REPO_URL: str = os.getenv("GITHUB_REPO_URL", "")
    GITHUB_BRANCH: str = os.getenv("GITHUB_BRANCH", "main")
    GITHUB_TOKEN: str = os.getenv("GITHUB_TOKEN", "")

    LOCAL_REPO_PATH: Path = Path(os.getenv("LOCAL_REPO_PATH", "/app/data/repo"))
    WIKI_PATH: Path = Path(os.getenv("WIKI_PATH", "/app/data/wiki"))
    DB_PATH: str = os.getenv("DB_PATH", "/app/data/wiki.db")
    STATE_PATH: Path = Path(os.getenv("STATE_PATH", "/app/data/state.json"))

    API_KEY: str = os.getenv("API_KEY", "change-me")

    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "")

    INCLUDE_DIRS: list[str] = [
        d.strip()
        for d in os.getenv("INCLUDE_DIRS", "").split(",")
        if d.strip()
    ]
    EXCLUDE_DIRS: list[str] = [
        d.strip()
        for d in os.getenv("EXCLUDE_DIRS", ".git,.obsidian,.trash").split(",")
        if d.strip()
    ]
    EXCLUDE_EXTS: list[str] = [
        e.strip()
        for e in os.getenv(
            "EXCLUDE_EXTS",
            ".png,.jpg,.jpeg,.gif,.webp,.mp4,.zip,.pdf",
        ).split(",")
        if e.strip()
    ]

    MAX_CHARS_PER_FILE: int = int(os.getenv("MAX_CHARS_PER_FILE", "12000"))

    SYNC_INTERVAL_MINUTES: int = int(os.getenv("SYNC_INTERVAL_MINUTES", "60"))
    AUTO_SYNC_ENABLED: bool = os.getenv("AUTO_SYNC_ENABLED", "true").lower() == "true"

    DIARY_AGGREGATE: bool = os.getenv("DIARY_AGGREGATE", "true").lower() == "true"
    DIARY_PERIOD: str = os.getenv("DIARY_PERIOD", "week")


settings = Settings()
