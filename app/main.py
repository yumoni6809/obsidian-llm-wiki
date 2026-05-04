import hashlib
import logging
import os
import re
import threading
from collections import defaultdict
from datetime import datetime, timezone
from typing import Annotated

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from fastapi import Depends, FastAPI

from app.auth import verify_api_key
from app.config import settings
from app.fts import get_page, init_db, rebuild_index, search
from app.git_sync import clone_or_pull
from app.parser import parse_markdown
from app.prompts import DIARY_WEEKLY_PROMPT
from app.schemas import (
    HealthResponse,
    PageRequest,
    PageResponse,
    SearchRequest,
    SearchResponse,
    SearchItem,
    SyncResponse,
)
from app.scanner import scan_markdown_files
from app.utils import load_state, save_state
from app.wiki_builder import build_wiki, save_wiki, _call_llm

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Obsidian LLM Wiki", version="1.0.0")

ApiKeyDep = Annotated[None, Depends(verify_api_key)]

scheduler = BackgroundScheduler()

DIARY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
WEEK_FOLDER_RE = re.compile(r"^week\d+$", re.IGNORECASE)
NON_DIARY_RE = re.compile(r"^(周总结|月总结|年总结)\.md$")
_sync_lock = threading.Lock()


def is_diary_file(rel_path: str) -> bool:
    norm = rel_path.replace(os.sep, "/")
    basename = norm.rsplit("/", 1)[-1]
    if not DIARY_RE.match(basename):
        return False
    parts = norm.split("/")
    if len(parts) >= 2 and parts[0] == "日记":
        if NON_DIARY_RE.match(basename):
            return False
        return True
    return len(parts) == 1


def _get_date_from_path(rel_path: str) -> datetime:
    basename = rel_path.replace(os.sep, "/").rsplit("/", 1)[-1]
    m = DIARY_RE.match(basename)
    if not m:
        raise ValueError(f"Not a diary file: {rel_path}")
    return datetime.strptime(m.group(1), "%Y-%m-%d")


def get_week_key(rel_path: str) -> str:
    norm = rel_path.replace(os.sep, "/")
    parts = norm.split("/")
    if len(parts) >= 2 and parts[0] == "日记":
        week_idx = -1
        for i, part in enumerate(parts):
            if WEEK_FOLDER_RE.match(part):
                week_idx = i
        if week_idx >= 0:
            parent = parts[week_idx - 1] if week_idx > 0 else ""
            week_name = parts[week_idx]
            return f"{parent}-{week_name}" if parent else week_name
        try:
            dt = _get_date_from_path(rel_path)
            iso_year, iso_week, _ = dt.isocalendar()
            return f"{iso_year}-W{iso_week:02d}"
        except ValueError:
            return "日记-unknown"
    dt = _get_date_from_path(rel_path)
    iso_year, iso_week, _ = dt.isocalendar()
    return f"{iso_year}-W{iso_week:02d}"


def read_diary_file(abs_path: str) -> str:
    with open(abs_path, "r", encoding="utf-8") as fh:
        return fh.read()


def group_diaries_by_week(files: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for f in files:
        week_key = get_week_key(f["relative_path"])
        groups[week_key].append(f)
    for key in groups:
        groups[key].sort(key=lambda x: x["relative_path"])
    return groups


def build_weekly_diary_wiki(week_key: str, diary_files: list[dict]) -> str:
    dated_files = []
    for f in diary_files:
        dt = _get_date_from_path(f["relative_path"])
        dated_files.append((dt, f))
    dated_files.sort(key=lambda x: x[0])

    start_date = dated_files[0][0].strftime("%Y-%m-%d")
    end_date = dated_files[-1][0].strftime("%Y-%m-%d")

    sources = []
    for dt, f in dated_files:
        text = read_diary_file(f["absolute_path"])
        sources.append(f"## {dt.strftime('%Y-%m-%d')}\n{text}")

    prompt = DIARY_WEEKLY_PROMPT.format(
        week_label=week_key,
        start_date=start_date,
        end_date=end_date,
        sources="\n\n".join(sources),
    )
    return _call_llm(prompt)


def cleanup_old_diary_state(state: dict) -> dict:
    to_remove = []
    for key in state:
        norm = key.replace(os.sep, "/")
        basename = norm.rsplit("/", 1)[-1]
        if DIARY_RE.match(basename) and is_diary_file(key):
            to_remove.append(key)
        elif key.startswith("diary:"):
            old_week = key[6:]
            if re.match(r"^\d{4}-W\d{2}$", old_week):
                to_remove.append(key)
    for key in to_remove:
        del state[key]
    if to_remove:
        logger.info(f"清理旧日记状态 {len(to_remove)} 条")
    return state


def compute_combined_sha(diary_files: list[dict]) -> str:
    h = hashlib.sha256()
    for f in diary_files:
        h.update(f["sha256"].encode())
    return h.hexdigest()


def run_sync() -> dict:
    if not _sync_lock.acquire(blocking=False):
        logger.warning("同步已在运行中，跳过本次调用")
        return {"status": "skipped", "error": "sync already running"}

    try:
        return _do_sync()
    finally:
        _sync_lock.release()


def _do_sync() -> dict:
    logger.info("同步开始...")
    errors: list[str] = []

    try:
        git_result = clone_or_pull()
    except Exception as e:
        logger.error(f"Git 同步失败: {e}")
        return {"status": "error", "error": str(e)}

    files = scan_markdown_files()
    state = load_state()

    if settings.DIARY_AGGREGATE:
        old_count = len(state)
        state = cleanup_old_diary_state(state)
        logger.info(f"清理旧状态: {old_count} -> {len(state)}")

    files_changed = 0
    wiki_generated = 0

    regular_files = []
    diary_files = []

    for f in files:
        if settings.DIARY_AGGREGATE and is_diary_file(f["relative_path"]):
            diary_files.append(f)
        else:
            regular_files.append(f)

    logger.info(f"文件分类: 普通 {len(regular_files)}, 日记 {len(diary_files)}")

    for f in regular_files:
        rel_path = f["relative_path"]
        sha = f["sha256"]

        if rel_path in state and state[rel_path]["sha256"] == sha:
            continue

        files_changed += 1

        try:
            parsed = parse_markdown(f["absolute_path"])
            content = build_wiki(parsed)
            wiki_filename = save_wiki(rel_path, sha, content)

            state[rel_path] = {
                "sha256": sha,
                "wiki_path": wiki_filename,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            wiki_generated += 1
        except Exception as e:
            errors.append(f"{rel_path}: {str(e)}")
            logger.warning(f"处理失败 {rel_path}: {e}")

    if diary_files and settings.DIARY_AGGREGATE:
        week_groups = group_diaries_by_week(diary_files)
        logger.info(f"日记周组: {len(week_groups)}")

        for week_key, week_diaries in week_groups.items():
            state_key = f"diary:{week_key}"
            combined_sha = compute_combined_sha(week_diaries)

            if state_key in state and state[state_key].get("sha256") == combined_sha:
                continue

            files_changed += len(week_diaries)

            try:
                content = build_weekly_diary_wiki(week_key, week_diaries)
                wiki_filename = save_wiki(f"日记__{week_key}", combined_sha, content)

                state[state_key] = {
                    "sha256": combined_sha,
                    "wiki_path": wiki_filename,
                    "source_files": [d["relative_path"] for d in week_diaries],
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                wiki_generated += 1
                logger.info(f"日记周记生成: {week_key} ({len(week_diaries)} 篇)")
            except Exception as e:
                errors.append(f"日记 {week_key}: {str(e)}")
                logger.warning(f"日记周记生成失败 {week_key}: {e}")

    save_state(state)
    rebuild_index()

    logger.info(
        f"同步完成: 总文件 {len(files)}, 日记 {len(diary_files)}, "
        f"变更 {files_changed}, 生成 Wiki {wiki_generated}, 错误 {len(errors)}"
    )

    return {
        "status": "ok",
        "git": git_result,
        "files_total": len(files),
        "files_changed": files_changed,
        "wiki_generated": wiki_generated,
        "errors": errors,
    }


@app.on_event("startup")
def startup() -> None:
    settings.WIKI_PATH.mkdir(parents=True, exist_ok=True)
    init_db()

    if settings.AUTO_SYNC_ENABLED:
        scheduler.add_job(
            run_sync,
            trigger=IntervalTrigger(minutes=settings.SYNC_INTERVAL_MINUTES),
            id="auto_sync",
            name=f"每 {settings.SYNC_INTERVAL_MINUTES} 分钟自动同步",
            replace_existing=True,
            max_instances=1,
        )
        scheduler.start()
        logger.info(f"自动同步已启动，间隔 {settings.SYNC_INTERVAL_MINUTES} 分钟")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@app.post("/sync", response_model=SyncResponse)
def sync(api_key: ApiKeyDep) -> SyncResponse:
    result = run_sync()
    if result.get("status") in ("skipped", "error"):
        return SyncResponse(
            status=result["status"],
            git={},
            files_total=0,
            files_changed=0,
            wiki_generated=0,
            errors=[result.get("error", "")],
        )
    return SyncResponse(**result)


@app.post("/search", response_model=SearchResponse)
def search_wiki(req: SearchRequest, api_key: ApiKeyDep) -> SearchResponse:
    results = search(req.query, req.top_k)
    return SearchResponse(
        query=req.query,
        results=[SearchItem(**r) for r in results],
    )


@app.post("/page", response_model=PageResponse)
def read_page(req: PageRequest, api_key: ApiKeyDep) -> PageResponse:
    content = get_page(req.wiki_path)
    if content is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Wiki page not found")
    return PageResponse(wiki_path=req.wiki_path, content=content)


@app.post("/reindex")
def reindex(api_key: ApiKeyDep) -> dict:
    count = rebuild_index()
    return {"status": "ok", "indexed": count}
