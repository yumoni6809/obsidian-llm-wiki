# Obsidian LLM Wiki 开发文档

## 1. 项目概述

Obsidian LLM Wiki 是一个基于 LLM 的 Obsidian 笔记知识库自动生成服务。它从 GitHub 仓库拉取 Obsidian Markdown 笔记，通过 LLM 将每篇笔记转换为结构化的 Wiki 卡片，并使用 SQLite FTS5 全文检索引擎提供高性能搜索能力。

### 1.1 核心特性

- **Git 同步**：定时从 GitHub 拉取 Obsidian 仓库最新内容
- **智能清洗**：自动移除 Obsidian 专有语法（Callout、WikiLink、Dataview 等）
- **LLM 生成**：调用 OpenAI 兼容 API 将原始笔记转换为结构化 Wiki
- **日记聚合**：自动将每日日记按周合并为一篇周记 Wiki
- **全文检索**：SQLite FTS5 提供高性能中文搜索
- **增量更新**：基于 SHA256 的去重机制，仅处理变更文件
- **自动同步**：APScheduler 驱动的后台定时任务

---

## 2. 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                      宿主机 (Windows)                        │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                Docker 容器                            │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │    │
│  │  │ FastAPI   │  │ APSched  │  │ SQLite FTS5      │  │    │
│  │  │ :8000     │  │ 每60分钟  │  │ wiki.db          │  │    │
│  │  └─────┬─────┘  └────┬─────┘  └────────┬─────────┘  │    │
│  │        │              │                  │            │    │
│  │  ┌─────▼──────────────▼──────────────────▼─────────┐ │    │
│  │  │              Pipeline 核心逻辑                    │ │    │
│  │  │  Git Sync → Scan → Parse → LLM Generate → Index │ │    │
│  │  └─────────────────────────────────────────────────┘ │    │
│  │                                                       │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │    │
│  │  │ /data/repo│  │ /data/wiki│  │ /data/state.json │  │    │
│  │  │ Git 克隆  │  │ Wiki 输出 │  │ 增量状态         │  │    │
│  │  └──────────┘  └──────────┘  └──────────────────┘  │    │
│  └─────────────────────────────────────────────────────┘    │
│                         │ volumes                            │
│                    ./data:/app/data                           │
└─────────────────────────────────────────────────────────────┘
         │                        │
    host.docker.internal     GitHub API
    :7897 (代理)            (Git 拉取)
```

### 2.1 数据流

```
GitHub Obsidian 仓库
        │
        ▼
   [1] Git Clone / Pull
        │
        ▼
   [2] Scanner 扫描 .md 文件
        │  计算 SHA256，与 state.json 对比
        ▼
   [3] Parser 清洗 Obsidian 语法
        │  移除 Callout/WikiLink/Dataview 等
        ▼
   [4] Wiki Builder 调用 LLM
        │  生成结构化 Wiki（JSON 格式）
        ▼
   [5] FTS5 Indexer 写入 SQLite
        │  title + tags + summary + content 全文索引
        ▼
   [6] State 保存 → state.json
```

---

## 3. 模块设计

### 3.1 模块职责表

| 模块 | 文件 | 职责 |
|------|------|------|
| **配置** | `config.py` | 环境变量加载、Pydantic Settings |
| **认证** | `auth.py` | API Key 鉴权 |
| **数据模型** | `schemas.py` | Pydantic 请求/响应模型 |
| **Git 同步** | `git_sync.py` | 仓库克隆、拉取、URL 构建 |
| **文件扫描** | `scanner.py` | 递归扫描 .md 文件、SHA256 计算 |
| **内容清洗** | `parser.py` | Obsidian 语法移除 |
| **Wiki 生成** | `wiki_builder.py` | LLM 调用、Wiki 解析、文件保存 |
| **全文检索** | `fts.py` | SQLite FTS5 索引管理 |
| **提示词** | `prompts.py` | LLM 提示词模板 |
| **工具函数** | `utils.py` | 状态文件读写、目录初始化 |
| **主入口** | `main.py` | FastAPI 应用、路由、同步逻辑、日记聚合 |

### 3.2 详细设计

#### 3.2.1 配置管理 (`config.py`)

使用 Pydantic `BaseSettings` 管理所有配置，支持 `.env` 文件和环境变量。

```python
class Settings(BaseSettings):
    # GitHub
    GITHUB_REPO_URL: str
    GITHUB_BRANCH: str = "main"
    GITHUB_TOKEN: str = ""

    # 路径
    LOCAL_REPO_PATH: str = "/app/data/repo"
    WIKI_PATH: str = "/app/data/wiki"
    DB_PATH: str = "/app/data/wiki.db"
    STATE_PATH: str = "/app/data/state.json"

    # API 鉴权
    API_KEY: str = "change-me"

    # LLM
    OPENAI_BASE_URL: str
    OPENAI_API_KEY: str
    OPENAI_MODEL: str

    # 同步范围
    INCLUDE_DIRS: str = ""
    EXCLUDE_DIRS: str = ".git,.obsidian,.trash"
    EXCLUDE_EXTS: str = ".png,.jpg,.jpeg,.gif,.webp,.mp4,.zip,.pdf"
    MAX_CHARS_PER_FILE: int = 12000

    # 自动同步
    AUTO_SYNC_ENABLED: bool = True
    SYNC_INTERVAL_MINUTES: int = 60

    # 日记聚合
    DIARY_AGGREGATE: bool = True
    DIARY_PERIOD: str = "week"
```

#### 3.2.2 Git 同步 (`git_sync.py`)

- **首次运行**：`git clone` 到 `LOCAL_REPO_PATH`
- **后续运行**：`git fetch --all` + `git reset --hard origin/{branch}`
- **URL 构建**：自动将 `GITHUB_TOKEN` 注入 HTTPS URL
- **代理支持**：通过 `HTTP_PROXY` / `HTTPS_PROXY` 环境变量

#### 3.2.3 文件扫描 (`scanner.py`)

```python
def scan_markdown_files() -> list[dict]:
    # 递归扫描 .md 文件
    # 返回 [{"absolute_path": ..., "relative_path": ..., "sha256": ...}, ...]
```

- 按 `INCLUDE_DIRS` 过滤包含目录
- 按 `EXCLUDE_DIRS` 排除目录
- 按 `EXCLUDE_EXTS` 排除文件扩展名
- 计算 SHA256 用于增量更新

#### 3.2.4 内容清洗 (`parser.py`)

`clean_for_llm(text)` 函数按顺序移除：

1. `---` frontmatter 分隔符
2. Obsidian Callout 语法 `> [!note]`
3. Wikilink `[[target|alias]]` → `alias`
4. Embed `![[file]]`
5. Dataview 代码块
6. 常规代码块
7. 图片链接
8. 表格
9. 空行合并

#### 3.2.5 Wiki 生成 (`wiki_builder.py`)

**生成流程**：
1. 解析 frontmatter 提取 `tags` 和 `summary`
2. 清洗内容
3. 截断到 `MAX_CHARS_PER_FILE`
4. 调用 LLM 生成 Wiki JSON
5. 解析 JSON 提取各字段
6. 格式化为 Markdown 保存

**Wiki 输出格式**：
```markdown
---
source: 原始文件路径
tags: [tag1, tag2]
generated: 2026-05-04T12:00:00
---

# 标题

## 概述
...

## 核心要点
...

## 详细解释
...

## 关键术语
...

## 实际应用
...

## 扩展关联
...

## 总结
...
```

#### 3.2.6 全文检索 (`fts.py`)

**数据库结构**：

```sql
CREATE TABLE wiki_fts (
    wiki_path TEXT PRIMARY KEY,
    title TEXT,
    tags TEXT,
    summary TEXT,
    content TEXT
);

-- FTS5 虚拟表
CREATE VIRTUAL TABLE wiki_fts USING fts5(
    wiki_path, title, tags, summary, content,
    content='wiki_fts', content_rowid='rowid'
);
```

**搜索接口**：
```python
def search(query: str, top_k: int = 10) -> list[dict]:
    # 使用 FTS5 MATCH 查询
    # 返回 snippet 摘要
```

#### 3.2.7 日记聚合 (`main.py`)

**检测逻辑** (`is_diary_file`)：
- 根目录下的 `YYYY-MM-DD.md` 文件
- `日记/` 子目录下的 `YYYY-MM-DD.md` 文件
- 排除非日记文件：`周总结.md`、`月总结.md`、`年总结.md`

**分组逻辑** (`group_diaries_by_week`)：
- 优先使用已有的 week 文件夹结构（如 `日记/26年上学期/3月/week0/`）
- 无 week 文件夹时按 ISO 周分组（如 `2024-W41`）
- 返回 `{week_key: [file_list]}` 字典

**生成逻辑** (`build_weekly_diary_wiki`)：
1. 按日期排序该周的所有日记文件
2. 拼接为 `## YYYY-MM-DD\n{content}` 格式
3. 使用 `DIARY_WEEKLY_PROMPT` 模板调用 LLM
4. 生成周记 Wiki 包含：本周概览、每日要点、主题变化、情绪曲线等

**增量更新**：
- 计算所有日记文件的组合 SHA256
- 与 `state.json` 中的 `diary:{week_key}` 条目对比
- 仅在 SHA256 变化时重新生成

---

## 4. API 设计

### 4.1 端点列表

| 方法 | 路径 | 认证 | 描述 |
|------|------|------|------|
| `GET` | `/health` | 否 | 健康检查 |
| `POST` | `/sync` | 是 | 触发手动同步 |
| `POST` | `/search` | 是 | Wiki 全文检索 |
| `GET` | `/page/{path:path}` | 是 | 获取 Wiki 原文 |

### 4.2 认证方式

所有需要认证的端点通过 `X-API-Key` 请求头传递 API Key：

```
X-API-Key: your-api-key-here
```

### 4.3 接口详情

#### POST /sync

触发一次完整的同步流程（Git 拉取 → 扫描 → 生成 → 索引）。

**响应**：
```json
{
    "status": "ok",
    "git": {"pulled": true, "commit": "abc1234"},
    "files_total": 968,
    "files_changed": 50,
    "wiki_generated": 50,
    "errors": []
}
```

**状态码**：
- `200`：同步完成（即使有部分错误）
- `401`：API Key 无效
- `409`：同步已在运行中（被同步锁跳过）

#### POST /search

**请求体**：
```json
{
    "query": "搜索关键词",
    "top_k": 10
}
```

**响应**：
```json
{
    "results": [
        {
            "title": "Wiki 标题",
            "wiki_path": "文件路径__hash.md",
            "summary": "摘要",
            "tags": ["tag1", "tag2"],
            "score": 1.5,
            "snippet": "匹配的文本片段..."
        }
    ]
}
```

#### GET /page/{path}

返回 Wiki 原始 Markdown 内容。

---

## 5. 日记聚合系统

### 5.1 设计目标

用户每天写一篇日记（`YYYY-MM-DD.md`），系统自动将一周的日记合并为一篇周记 Wiki，包含：

- 本周概览
- 每日要点
- 主题与变化
- 情绪曲线
- 待跟进事项

### 5.2 支持的目录结构

```
日记/
├── 26年上学期/
│   ├── 3月/
│   │   ├── week0/
│   │   │   ├── 2026-02-09.md
│   │   │   ├── 2026-02-10.md
│   │   │   └── 周总结.md
│   │   └── week1/
│   │       └── ...
│   └── 4月/
│       └── ...
├── 25年暑假/
│   └── 7月/
│       └── week30/
│           └── ...
└── 24年归档/          ← 无 week 子文件夹，按 ISO 周分组
    └── 10月/
        └── 2024-10-15.md
```

### 5.3 分组策略

| 场景 | 分组方式 | 示例 Key |
|------|----------|----------|
| 有 week 文件夹 | `{月}-{weekN}` | `3月-week0` |
| 无 week 文件夹 | ISO 周 | `2024-W41` |
| 根目录日记 | ISO 周 | `2026-W18` |

### 5.4 排除规则

以下文件不作为日记处理，而是作为普通 Wiki 单独生成：

- `周总结.md`、`月总结.md`、`年总结.md`
- 文件名不符合 `YYYY-MM-DD.md` 格式的文件
- 如：`高四计划.md`、`期末冲刺.md`、`OOP错题整理/` 等

---

## 6. 自动同步机制

### 6.1 APScheduler 集成

```python
from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()
scheduler.add_job(
    run_sync,
    "interval",
    minutes=settings.SYNC_INTERVAL_MINUTES,
    id="auto_sync",
    name=f"每 {settings.SYNC_INTERVAL_MINUTES} 分钟自动同步",
)
```

### 6.2 同步锁

使用 `threading.Lock` 防止自动同步和手动同步并发执行：

```python
_sync_lock = threading.Lock()

def run_sync() -> dict:
    if not _sync_lock.acquire(blocking=False):
        return {"status": "skipped", "error": "sync already running"}
    try:
        return _do_sync()
    finally:
        _sync_lock.release()
```

### 6.3 增量更新

- 每个文件的 SHA256 哈希存储在 `state.json` 中
- 仅当文件内容变化时才重新调用 LLM
- 日记周组使用组合 SHA256（所有日记文件哈希的拼接）

---

## 7. Docker 部署

### 7.1 Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

ARG HTTP_PROXY
ARG HTTPS_PROXY

RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 7.2 docker-compose.yml

```yaml
services:
  obsidian-llm-wiki:
    build:
      context: .
      args:
        HTTP_PROXY: http://host.docker.internal:7897
        HTTPS_PROXY: http://host.docker.internal:7897
    container_name: obsidian-llm-wiki
    ports:
      - "8000:8000"
    env_file:
      - .env
    environment:
      - HTTP_PROXY=http://host.docker.internal:7897
      - HTTPS_PROXY=http://host.docker.internal:7897
    extra_hosts:
      - "host.docker.internal:host-gateway"
    volumes:
      - ./data:/app/data
    restart: unless-stopped
```

### 7.3 数据卷

| 容器路径 | 宿主机路径 | 用途 |
|----------|------------|------|
| `/app/data/repo` | `./data/repo` | Git 克隆的 Obsidian 仓库 |
| `/app/data/wiki` | `./data/wiki` | 生成的 Wiki 文件 |
| `/app/data/wiki.db` | `./data/wiki.db` | SQLite FTS5 数据库 |
| `/app/data/state.json` | `./data/state.json` | 增量同步状态 |

---

## 8. 依赖说明

| 依赖 | 版本 | 用途 |
|------|------|------|
| `fastapi` | latest | Web 框架 |
| `uvicorn[standard]` | latest | ASGI 服务器 |
| `python-dotenv` | latest | .env 文件加载 |
| `GitPython` | latest | Git 操作 |
| `openai` | latest | OpenAI 兼容 API 客户端 |
| `python-frontmatter` | latest | YAML frontmatter 解析 |
| `pydantic` | latest | 数据验证 |
| `apscheduler` | latest | 后台定时任务 |

---

## 9. 扩展指南

### 9.1 添加新的清洗规则

在 `app/parser.py` 的 `clean_for_llm()` 函数中添加新的正则替换：

```python
def clean_for_llm(text: str) -> str:
    # ... 现有规则 ...
    text = re.sub(r"你的新规则", "替换内容", text)
    return text
```

### 9.2 自定义 Wiki 输出格式

修改 `app/prompts.py` 中的 `SYSTEM_PROMPT` 模板，调整 JSON Schema 和输出要求。

### 9.3 添加新的聚合周期

目前支持 `week`（周），可扩展为 `month`（月）：

1. 在 `main.py` 中添加 `group_diaries_by_month()` 函数
2. 在 `prompts.py` 中添加 `DIARY_MONTHLY_PROMPT` 模板
3. 在 `run_sync()` 中根据 `DIARY_PERIOD` 配置选择分组策略

### 9.4 接入其他存储后端

当前使用 SQLite FTS5，可扩展为 Elasticsearch、MeiliSearch 等：

1. 实现 `search()` 和 `rebuild_index()` 接口
2. 在 `main.py` 中替换调用

---

## 10. 已知问题与限制

1. **中文分词**：SQLite FTS5 默认按字符分词，对中文支持有限。可通过 `unicode61` tokenizer 或外部分词库优化。
2. **LLM 输出格式**：LLM 可能返回非标准 JSON（如包含 markdown 代码块），当前使用正则提取。
3. **并发限制**：同一时间只能运行一个同步任务（通过同步锁保证）。
4. **代理依赖**：容器内网络需要通过宿主机代理访问外网。
5. **大文件处理**：超过 `MAX_CHARS_PER_FILE` 的文件会被截断，可能丢失末尾内容。
