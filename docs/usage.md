# Obsidian LLM Wiki 使用文档

## 1. 快速开始

### 1.1 环境要求

- **Docker** 20.10+ 及 **Docker Compose** v2
- **Git**（Docker 构建时自动安装）
- 一个 **OpenAI 兼容的 LLM API**（如 OpenAI、MiMo、Ollama、New API 等）
- 一个包含 Obsidian 笔记的 **GitHub 仓库**

### 1.2 获取项目

```bash
git clone https://github.com/yourname/obsidian-llm-wiki.git
cd obsidian-llm-wiki
```

### 1.3 配置环境变量

复制示例配置文件并编辑：

```bash
cp .env.example .env
```

编辑 `.env` 文件，填写以下必填项：

```env
# GitHub 仓库（必填）
GITHUB_REPO_URL=https://github.com/yourname/your-obsidian-repo.git
GITHUB_BRANCH=main
GITHUB_TOKEN=ghp_xxxxxxxxxxxx

# LLM 配置（必填）
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_API_KEY=sk-xxxxxxxxxxxx
OPENAI_MODEL=gpt-4o-mini

# API 鉴权（建议修改）
API_KEY=your-secure-api-key
```

### 1.4 启动服务

```bash
docker compose up -d
```

服务启动后会自动执行首次同步（Git 克隆 + 文件扫描 + LLM 生成 + 索引构建）。

### 1.5 验证服务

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

---

## 2. 配置详解

### 2.1 GitHub 配置

| 变量 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `GITHUB_REPO_URL` | 是 | - | GitHub 仓库 HTTPS URL |
| `GITHUB_BRANCH` | 否 | `main` | 拉取的分支名 |
| `GITHUB_TOKEN` | 否 | - | GitHub Personal Access Token（私有仓库必须） |

**获取 GitHub Token**：
1. 访问 https://github.com/settings/tokens
2. 点击 "Generate new token (classic)"
3. 勾选 `repo` 权限
4. 复制生成的 token

### 2.2 LLM 配置

| 变量 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `OPENAI_BASE_URL` | 是 | - | API 端点（如 `https://api.openai.com/v1`） |
| `OPENAI_API_KEY` | 是 | - | API Key |
| `OPENAI_MODEL` | 是 | - | 模型名称（如 `gpt-4o-mini`、`mimo-v2.5-pro`） |

**兼容的 API 服务**：
- OpenAI（`gpt-4o-mini`、`gpt-4o` 等）
- MiMo（`mimo-v2.5-pro`）
- Ollama（`http://localhost:11434/v1`）
- New API、One API 等中转服务
- 任何 OpenAI 兼容的 API 网关

### 2.3 同步范围

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `INCLUDE_DIRS` | 空（全部） | 仅处理这些目录下的文件，逗号分隔 |
| `EXCLUDE_DIRS` | `.git,.obsidian,.trash` | 排除的目录，逗号分隔 |
| `EXCLUDE_EXTS` | `.png,.jpg,...,.pdf` | 排除的文件扩展名，逗号分隔 |
| `MAX_CHARS_PER_FILE` | `12000` | 单文件最大字符数（超出截断） |

**示例**：
```env
# 仅处理博客和笔记目录
INCLUDE_DIRS=博客,技术笔记,项目记录

# 额外排除截图目录
EXCLUDE_DIRS=.git,.obsidian,.trash,仓库/截图
```

### 2.4 自动同步

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `AUTO_SYNC_ENABLED` | `true` | 是否启用自动同步 |
| `SYNC_INTERVAL_MINUTES` | `60` | 同步间隔（分钟） |

### 2.5 日记聚合

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DIARY_AGGREGATE` | `true` | 是否启用日记按周聚合 |
| `DIARY_PERIOD` | `week` | 聚合周期（目前仅支持 `week`） |

---

## 3. API 接口

### 3.1 健康检查

```
GET /health
```

无需认证。

**响应**：
```json
{"status": "ok"}
```

### 3.2 手动同步

```
POST /sync
X-API-Key: your-api-key
```

触发一次完整的同步流程。如果同步已在运行中，返回 `skipped` 状态。

**响应示例**：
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

### 3.3 搜索 Wiki

```
POST /search
X-API-Key: your-api-key
Content-Type: application/json

{
    "query": "搜索关键词",
    "top_k": 10
}
```

**响应示例**：
```json
{
    "results": [
        {
            "title": "Wiki 标题",
            "wiki_path": "文件名__hash.md",
            "summary": "摘要内容",
            "tags": ["tag1", "tag2"],
            "score": 1.5,
            "snippet": "匹配的文本片段..."
        }
    ]
}
```

### 3.4 获取 Wiki 原文

```
GET /page/{wiki_path}
X-API-Key: your-api-key
```

返回 Wiki 的原始 Markdown 内容。

---

## 4. 日记聚合功能

### 4.1 功能说明

如果你每天写日记，系统会自动将一周的日记合并为一篇**周记 Wiki**，包含：

- **本周概览**：一周的整体主题和节奏
- **每日要点**：每天的核心事件
- **主题与变化**：贯穿一周的主题
- **值得记住的事**：重要里程碑或成就
- **情绪曲线**：一周的情绪变化
- **待跟进事项**：未完成的任务

### 4.2 支持的目录结构

系统支持以下日记目录结构：

```
日记/
├── 26年上学期/
│   ├── 3月/
│   │   ├── week0/
│   │   │   ├── 2026-02-09.md
│   │   │   ├── 2026-02-10.md
│   │   │   └── 周总结.md      ← 不参与聚合，单独生成 Wiki
│   │   └── week1/
│   │       └── ...
│   └── 4月/
│       └── ...
├── 25年暑假/
│   └── 7月/
│       └── week30/
│           └── ...
└── 24年归档/
    └── 10月/
        └── 2024-10-15.md      ← 无 week 文件夹，按 ISO 周自动分组
```

根目录下的日记文件（如 `2026-05-01.md`）也会被识别和聚合。

### 4.3 排除规则

以下文件**不参与**日记聚合，而是作为普通 Wiki 单独处理：

- `周总结.md`、`月总结.md`、`年总结.md`
- 文件名不符合 `YYYY-MM-DD.md` 格式的文件
- 子目录中的非日记文件（如 `OOP错题整理/`、`高四计划.md` 等）

### 4.4 禁用日记聚合

如果不需要此功能，在 `.env` 中设置：

```env
DIARY_AGGREGATE=false
```

---

## 5. 常见操作

### 5.1 查看日志

```bash
# 实时查看日志
docker logs -f obsidian-llm-wiki

# 查看最近 50 行
docker logs --tail 50 obsidian-llm-wiki

# 查看包含错误的日志
docker logs obsidian-llm-wiki 2>&1 | grep -i "error\|warning"
```

### 5.2 重启服务

```bash
docker compose restart
```

### 5.3 重新构建（代码更新后）

```bash
docker compose build --no-cache
docker compose up -d
```

### 5.4 查看同步状态

```bash
# 查看 state.json 中的条目数
docker exec obsidian-llm-wiki python -c "
import json
with open('/app/data/state.json') as f:
    d = json.load(f)
print(f'总条目: {len(d)}')
print(f'日记周组: {sum(1 for k in d if k.startswith(\"diary:\"))}')
"
```

### 5.5 手动重建索引

```bash
docker exec obsidian-llm-wiki python -c "
from app.fts import rebuild_index
count = rebuild_index()
print(f'已索引 {count} 个 Wiki 文件')
"
```

### 5.6 清除所有数据重新开始

```bash
docker compose down
rm -rf data/
docker compose up -d
```

---

## 6. VCP 插件集成

本项目可以作为 VCP（Virtual Chat Platform）的插件使用，让 AI 助手（如律/Ritsu）直接调用 Wiki 搜索和页面获取功能。

### 6.1 插件架构

```
VCP Front (律/Ritsu)
    │
    │ TOOL_REQUEST
    ▼
VCP Back (PluginManager)
    │
    │ HTTP POST
    ▼
LLM Wiki Service (:8000)
    ├── /search  → 搜索 Wiki
    └── /page    → 获取 Wiki 原文
```

### 6.2 配置步骤

1. **插件目录**：将 LLMWiki 插件放入 `VCPToolBox/Plugin/LLMWiki/`
2. **插件清单**：`plugin-manifest.json` 中 `tool_name` 必须为 `LLMWiki`
3. **Agent 配置**：在律的 `config.json` 中添加 `{{VCPLLMWiki}}` 占位符
4. **工具描述**：在 `supertool.txt` 中添加工具说明

### 6.3 调用示例

律/Ritsu 可以通过以下方式调用：

```
搜索 Wiki：tool_name=LLMWiki, action=search, query=关键词
获取页面：tool_name=LLMWiki, action=page, query=文件路径
```

---

## 7. 故障排除

### 7.1 Git 同步失败

**症状**：日志显示 `Git pull 失败`

**可能原因**：
- GitHub Token 无效或过期
- 仓库 URL 错误
- 网络代理未启动

**解决**：
```bash
# 测试 Git 连通性
docker exec obsidian-llm-wiki git ls-remote --heads https://github.com/your/repo.git
```

### 7.2 LLM API 调用失败

**症状**：日志显示 `LLM 调用失败` 或 `page not found`

**可能原因**：
- API Key 无效
- API 端点不可达
- frp 隧道未启动（如果使用 frp 转发）

**解决**：
```bash
# 测试 API 连通性
docker exec obsidian-llm-wiki python -c "
from openai import OpenAI
client = OpenAI(base_url='YOUR_BASE_URL', api_key='YOUR_KEY')
r = client.chat.completions.create(model='YOUR_MODEL', messages=[{'role':'user','content':'say ok'}], max_tokens=5)
print(r.choices[0].message.content)
"
```

### 7.3 代理连接失败

**症状**：日志显示 `Connection refused` 或 `proxy connect failed`

**解决**：
- 确保宿主机代理软件正在运行
- 确保代理监听端口与 `docker-compose.yml` 中配置一致（默认 7897）
- 如果不需要代理，从 `docker-compose.yml` 中移除所有 proxy 相关配置

### 7.4 同步卡住不动

**症状**：同步似乎停止了，日志没有新输出

**可能原因**：
- LLM API 响应缓慢
- 大量文件需要处理（首次同步）

**解决**：
```bash
# 查看当前是否在运行
docker logs --since 30s obsidian-llm-wiki

# 如果确认卡住，重启容器
docker restart obsidian-llm-wiki
```

### 7.5 搜索无结果

**症状**：搜索返回空结果

**可能原因**：
- FTS5 索引未构建或过期
- 搜索词太短（FTS5 默认需要至少 2 个字符）

**解决**：
```bash
# 手动重建索引
docker exec obsidian-llm-wiki python -c "
from app.fts import rebuild_index
rebuild_index()
print('索引已重建')
"
```

---

## 8. 性能参考

基于实际测试数据（968 个文件、76 个日记周组）：

| 指标 | 数值 |
|------|------|
| 首次同步总时间 | ~90 分钟 |
| 单次 LLM 调用耗时 | ~20 秒 |
| 普通文件处理速度 | ~200 个/小时 |
| 日记周组处理速度 | ~70 个/小时 |
| 增量同步（少量变更） | < 2 分钟 |
| FTS5 搜索响应时间 | < 100ms |
| 内存占用 | ~200MB |
| 磁盘占用（562 Wiki） | ~15MB |

---

## 9. 最佳实践

1. **定期备份 `data/` 目录**：包含所有 Wiki 文件、数据库和同步状态
2. **使用私有仓库存放日记**：确保隐私安全
3. **合理设置 `SYNC_INTERVAL_MINUTES`**：太频繁会消耗 API 额度，太稀疏会导致 Wiki 过期
4. **使用 `INCLUDE_DIRS` 限制范围**：避免处理无关文件，节省 LLM 调用
5. **监控 API 用量**：每个文件消耗一次 LLM 调用
6. **保持代理稳定**：Git 和 LLM API 都依赖网络代理
