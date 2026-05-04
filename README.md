# Obsidian LLM Wiki

基于 LLM 的 Obsidian 笔记知识库自动生成服务。从 GitHub 拉取 Obsidian 笔记，通过 LLM 转换为结构化 Wiki，并提供全文检索能力。

## 特性

- **Git 同步**：定时从 GitHub 拉取 Obsidian 仓库最新内容
- **智能清洗**：自动移除 Obsidian 专有语法（Callout、WikiLink、Dataview 等）
- **LLM 生成**：调用 OpenAI 兼容 API 将原始笔记转换为结构化 Wiki 卡片
- **日记聚合**：自动将每日日记按周合并为一篇周记 Wiki
- **全文检索**：SQLite FTS5 提供高性能搜索
- **增量更新**：基于 SHA256 去重，仅处理变更文件
- **自动同步**：APScheduler 驱动的后台定时任务（默认每 60 分钟）
- **Docker 部署**：一键启动，开箱即用

## 快速开始

### 环境要求

- Docker 20.10+ 及 Docker Compose v2
- 一个 OpenAI 兼容的 LLM API
- 一个包含 Obsidian 笔记的 GitHub 仓库

### 安装步骤

```bash
# 1. 克隆项目
git clone https://github.com/yourname/obsidian-llm-wiki.git
cd obsidian-llm-wiki

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env，填写 GitHub 仓库地址和 LLM API 配置

# 3. 启动服务
docker compose up -d
```

### 配置 `.env`

```env
# GitHub 仓库
GITHUB_REPO_URL=https://github.com/yourname/your-obsidian-repo.git
GITHUB_BRANCH=main
GITHUB_TOKEN=ghp_xxxxxxxxxxxx

# LLM 配置（兼容 OpenAI / MiMo / Ollama 等）
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_API_KEY=sk-xxxxxxxxxxxx
OPENAI_MODEL=gpt-4o-mini

# API 鉴权
API_KEY=your-secure-api-key

# 自动同步
AUTO_SYNC_ENABLED=true
SYNC_INTERVAL_MINUTES=60

# 日记聚合
DIARY_AGGREGATE=true
DIARY_PERIOD=week
```

### 验证

```bash
# 健康检查
curl http://localhost:8000/health

# 手动触发同步
curl -X POST http://localhost:8000/sync \
  -H "X-API-Key: your-secure-api-key"

# 搜索 Wiki
curl -X POST http://localhost:8000/search \
  -H "X-API-Key: your-secure-api-key" \
  -H "Content-Type: application/json" \
  -d '{"query": "搜索关键词", "top_k": 10}'
```

## 系统架构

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

## API 接口

| 方法 | 路径 | 认证 | 描述 |
|------|------|------|------|
| `GET` | `/health` | 否 | 健康检查 |
| `POST` | `/sync` | 是 | 触发手动同步 |
| `POST` | `/search` | 是 | Wiki 全文检索 |
| `GET` | `/page/{path}` | 是 | 获取 Wiki 原文 |

认证方式：请求头 `X-API-Key: your-api-key`

### 搜索接口

```json
// POST /search
{
    "query": "搜索关键词",
    "top_k": 10
}

// 响应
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

## 日记聚合

系统支持将每日日记自动合并为周记 Wiki。

### 支持的目录结构

```
日记/
├── 26年上学期/
│   ├── 3月/
│   │   ├── week0/
│   │   │   ├── 2026-02-09.md
│   │   │   ├── 2026-02-10.md
│   │   │   └── 周总结.md      ← 单独生成 Wiki，不参与聚合
│   │   └── week1/
│   │       └── ...
│   └── 4月/
│       └── ...
└── 24年归档/
    └── 10月/
        └── 2024-10-15.md      ← 按 ISO 周自动分组
```

根目录下的日记文件（如 `2026-05-01.md`）也会被识别和聚合。

### 周记 Wiki 包含内容

- 本周概览
- 每日要点
- 主题与变化
- 值得记住的事
- 情绪曲线
- 待跟进事项

### 禁用日记聚合

```env
DIARY_AGGREGATE=false
```

## 项目结构

```
obsidian-llm-wiki/
├── app/
│   ├── __init__.py          # 包标记
│   ├── main.py              # FastAPI 主入口、路由、同步逻辑、日记聚合
│   ├── config.py            # 配置管理（Pydantic Settings）
│   ├── auth.py              # API Key 鉴权
│   ├── schemas.py           # 请求/响应数据模型
│   ├── git_sync.py          # Git 克隆、拉取
│   ├── scanner.py           # 文件扫描、SHA256 计算
│   ├── parser.py            # Obsidian 语法清洗
│   ├── wiki_builder.py      # LLM 调用、Wiki 生成
│   ├── fts.py               # SQLite FTS5 全文检索
│   ├── prompts.py           # LLM 提示词模板
│   └── utils.py             # 工具函数
├── docs/
│   ├── development.md       # 开发文档
│   └── usage.md             # 使用文档
├── Dockerfile               # Docker 镜像定义
├── docker-compose.yml       # Docker Compose 编排
├── requirements.txt         # Python 依赖
├── .env.example             # 环境变量示例
├── .env                     # 环境变量（不提交）
└── README.md                # 本文件
```

## 技术栈

- **Web 框架**：FastAPI + Uvicorn
- **LLM 客户端**：OpenAI Python SDK
- **数据库**：SQLite + FTS5 全文检索
- **Git 操作**：GitPython
- **定时任务**：APScheduler
- **容器化**：Docker + Docker Compose
- **配置管理**：Pydantic Settings + python-dotenv

## 依赖

```
fastapi
uvicorn[standard]
python-dotenv
GitPython
openai
python-frontmatter
pydantic
apscheduler
```

## 文档

- [开发文档](docs/development.md) - 架构设计、模块详解、数据库结构、扩展指南
- [使用文档](docs/usage.md) - 安装配置、API 接口、日记聚合、故障排除

## 常见问题

### Git 同步失败
检查 `GITHUB_TOKEN` 是否有效，仓库 URL 是否正确。

### LLM API 调用失败
检查 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY` 是否正确。如果使用 frp 转发，确保隧道正常运行。

### 搜索无结果
手动重建索引：
```bash
docker exec obsidian-llm-wiki python -c "from app.fts import rebuild_index; rebuild_index()"
```

### 代理问题
如果需要代理访问外网，确保代理软件正在运行，并修改 `docker-compose.yml` 中的代理端口。

## 性能参考

| 指标 | 数值 |
|------|------|
| 首次同步（968 文件） | ~90 分钟 |
| 单次 LLM 调用 | ~20 秒 |
| 增量同步（少量变更） | < 2 分钟 |
| FTS5 搜索响应 | < 100ms |
| 内存占用 | ~200MB |

## License

MIT
