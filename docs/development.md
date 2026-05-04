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

### 3.2 模块说明

#### 3.2.1 配置管理 (`config.py`)

使用 Pydantic `BaseSettings` 管理所有配置，支持 `.env` 文件和环境变量。配置分为以下几组：

| 配置组 | 包含的变量 | 说明 |
|--------|-----------|------|
| GitHub | `GITHUB_REPO_URL`、`GITHUB_BRANCH`、`GITHUB_TOKEN` | 仓库地址、分支、认证 Token |
| 路径 | `LOCAL_REPO_PATH`、`WIKI_PATH`、`DB_PATH`、`STATE_PATH` | 容器内数据路径 |
| API 鉴权 | `API_KEY` | 本服务的访问密钥 |
| LLM | `OPENAI_BASE_URL`、`OPENAI_API_KEY`、`OPENAI_MODEL` | LLM API 连接信息 |
| 同步范围 | `INCLUDE_DIRS`、`EXCLUDE_DIRS`、`EXCLUDE_EXTS`、`MAX_CHARS_PER_FILE` | 文件过滤与截断 |
| 自动同步 | `AUTO_SYNC_ENABLED`、`SYNC_INTERVAL_MINUTES` | 后台定时任务 |
| 日记聚合 | `DIARY_AGGREGATE`、`DIARY_PERIOD` | 日记按周聚合 |

#### 3.2.2 Git 同步 (`git_sync.py`)

- **首次运行**：`git clone` 到 `LOCAL_REPO_PATH`
- **后续运行**：`git fetch --all` + `git reset --hard origin/{branch}`
- **URL 构建**：自动将 `GITHUB_TOKEN` 注入 HTTPS URL
- **代理支持**：通过 `HTTP_PROXY` / `HTTPS_PROXY` 环境变量

#### 3.2.3 文件扫描 (`scanner.py`)

递归扫描仓库目录中的 `.md` 文件，返回文件路径和 SHA256 哈希列表。

- 按 `INCLUDE_DIRS` 过滤包含目录
- 按 `EXCLUDE_DIRS` 排除目录
- 按 `EXCLUDE_EXTS` 排除文件扩展名
- 计算 SHA256 用于增量更新

#### 3.2.4 内容清洗 (`parser.py`)

`clean_for_llm()` 函数按顺序移除以下 Obsidian 专有语法：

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

**Wiki 输出结构**：

每个 Wiki 文件包含以下标准章节：
- 概述
- 核心要点
- 详细解释
- 关键术语
- 实际应用
- 扩展关联
- 总结

文件头包含 YAML frontmatter，记录 `source`（原始文件路径）、`tags`（标签列表）和 `generated`（生成时间）。

#### 3.2.6 全文检索 (`fts.py`)

使用 SQLite FTS5 虚拟表实现全文检索，索引字段包括：

| 字段 | 说明 |
|------|------|
| `wiki_path` | Wiki 文件路径（主键） |
| `title` | Wiki 标题 |
| `tags` | 标签（空格分隔） |
| `summary` | 摘要 |
| `content` | 正文内容 |

提供 `rebuild_index()` 全量重建和 `search(query, top_k)` 搜索两个核心接口。搜索结果包含 BM25 相关性评分和文本片段摘要。

#### 3.2.7 日记聚合 (`main.py`)

**检测逻辑** (`is_diary_file`)：
- 检测 `日记/` 目录下的文件
- 文件名必须符合 `YYYY-MM-DD.md` 格式
- 排除非日记文件：`周总结.md`、`月总结.md`、`年总结.md`

**分组逻辑** (`group_diaries_by_week`)：
- 优先使用已有的 week 文件夹结构（如 `日记/26年上学期/3月/week0/`）
- 无 week 文件夹时按 ISO 周分组（如 `2024-W41`）
- 返回 `{week_key: [file_list]}` 字典

**生成逻辑** (`build_weekly_diary_wiki`)：
1. 按日期排序该周的所有日记文件
2. 拼接为统一格式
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

所有需要认证的端点通过 `X-API-Key` 请求头传递 API Key。

### 4.3 接口详情

#### POST /sync

触发一次完整的同步流程（Git 拉取 → 扫描 → 生成 → 索引）。

**响应**包含：
- `status`：同步状态（`ok`、`skipped`、`error`）
- `git`：Git 拉取信息（是否拉取、最新 commit）
- `files_total`：总文件数
- `files_changed`：变更文件数
- `wiki_generated`：生成的 Wiki 数量
- `errors`：错误列表

**状态码**：
- `200`：同步完成（即使有部分错误）
- `401`：API Key 无效
- `409`：同步已在运行中（被同步锁跳过）

#### POST /search

搜索 Wiki 内容，返回匹配结果列表。

**请求体**：
- `query`：搜索关键词
- `top_k`：返回结果数量（默认 10）

**响应**包含结果列表，每个结果包含：`title`、`wiki_path`、`summary`、`tags`、`score`（BM25 评分）、`snippet`（匹配片段）。

#### GET /page/{path}

返回 Wiki 的原始 Markdown 内容。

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

使用 `BackgroundScheduler` 在后台定时执行同步任务，默认每 60 分钟触发一次。通过 `AUTO_SYNC_ENABLED` 和 `SYNC_INTERVAL_MINUTES` 环境变量控制。

### 6.2 同步锁

使用 `threading.Lock` 防止自动同步和手动同步并发执行。当一个同步任务正在运行时，新的同步请求会被跳过并返回 `skipped` 状态，避免状态文件被并发写入导致数据丢失。

### 6.3 增量更新

- 每个文件的 SHA256 哈希存储在 `state.json` 中
- 仅当文件内容变化时才重新调用 LLM
- 日记周组使用组合 SHA256（所有日记文件哈希的拼接）

---

## 7. Docker 部署

### 7.1 Dockerfile

基于 `python:3.11-slim`，安装 `git` 和 Python 依赖。支持通过 `ARG HTTP_PROXY` / `ARG HTTPS_PROXY` 在构建时配置代理。

### 7.2 docker-compose.yml

服务配置要点：
- 通过 `build.args` 传递代理配置给构建过程
- 通过 `environment` 设置运行时代理
- `extra_hosts` 添加 `host.docker.internal` 映射宿主机
- `volumes` 挂载 `./data:/app/data` 持久化数据
- `env_file` 加载 `.env` 环境变量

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

在 `app/parser.py` 的 `clean_for_llm()` 函数中添加新的正则替换即可。该函数按顺序执行所有清洗规则，新增规则追加到末尾即可。

### 9.2 自定义 Wiki 输出格式

修改 `app/prompts.py` 中的 `SYSTEM_PROMPT` 模板，调整 JSON Schema 和输出要求。Wiki Builder 会根据新的 JSON 结构解析 LLM 输出并生成对应的 Markdown。

### 9.3 添加新的聚合周期

目前支持 `week`（周），可扩展为 `month`（月）：

1. 在 `main.py` 中添加新的分组函数（如 `group_diaries_by_month()`）
2. 在 `prompts.py` 中添加对应的提示词模板
3. 在同步流程中根据 `DIARY_PERIOD` 配置选择分组策略

### 9.4 接入其他存储后端

当前使用 SQLite FTS5，可扩展为 Elasticsearch、MeiliSearch 等：

1. 实现 `search()` 和 `rebuild_index()` 接口
2. 在主入口模块中替换调用

---

## 10. 已知问题与限制

1. **中文分词**：SQLite FTS5 默认按字符分词，对中文支持有限。可通过 `unicode61` tokenizer 或外部分词库优化。
2. **LLM 输出格式**：LLM 可能返回非标准 JSON（如包含 markdown 代码块），当前使用正则提取。
3. **并发限制**：同一时间只能运行一个同步任务（通过同步锁保证）。
4. **代理依赖**：容器内网络需要通过宿主机代理访问外网。
5. **大文件处理**：超过 `MAX_CHARS_PER_FILE` 的文件会被截断，可能丢失末尾内容。
