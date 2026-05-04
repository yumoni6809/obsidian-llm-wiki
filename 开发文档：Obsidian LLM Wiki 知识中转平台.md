# 开发文档：Obsidian LLM Wiki 知识中转平台

## 一、项目目标

开发一个可 Docker 部署的个人知识中转平台，用于从 GitHub 拉取 Obsidian Markdown 笔记，调用 OpenAI-compatible LLM 将原始笔记整理成结构化 Markdown Wiki，并提供全文检索 API，供后续 VCP、Agent、Dify、机器人或其他工作流调用。

本项目第一版不做传统向量数据库 RAG，而是实现：

```
GitHub Obsidian 笔记→ LLM Wiki 编译→ SQLite FTS5 全文检索→ FastAPI HTTP 服务
```

---

## 二、项目定位

这个项目不是普通笔记同步工具，也不是单纯 RAG。

它是：

```
个人知识中转平台 / Personal Knowledge Backend
```

它负责：

```
1. 从 GitHub 获取用户的 Obsidian 笔记2. 清洗 Obsidian Markdown 语法3. 调用 LLM 将笔记整理成结构化 Wiki4. 对生成的 Wiki 建立全文检索5. 对外提供 API6. 后续可作为 VCP 的知识工具
```

---

## 三、第一版功能范围

### 必须实现

```
1. 从 GitHub clone / pull 笔记仓库2. 扫描 Markdown 文件3. 支持 include / exclude 配置4. 解析 YAML frontmatter5. 清洗 Obsidian 链接和图片语法6. 调用 OpenAI-compatible LLM 生成 Source Summary7. 将生成内容保存为 Markdown Wiki 文件8. 使用 SQLite FTS5 建立全文检索索引9. 提供 /health、/sync、/search、/page API10. 支持 Docker Compose 部署11. API 使用 X-API-Key 鉴权
```

### 暂不实现

```
1. 向量数据库2. rerank3. GitHub Webhook4. 前端页面5. 多用户系统6. 权限后台7. 复杂知识图谱8. 双向同步 Obsidian
```

---

## 四、技术栈

```
Python 3.11FastAPISQLite FTS5GitPythonpython-frontmatterOpenAI Python SDKpython-dotenvDockerDocker Compose
```

---

## 五、项目结构

```
obsidian-llm-wiki/├── app/│   ├── main.py              # FastAPI 入口│   ├── config.py            # 环境变量配置│   ├── auth.py              # API Key 校验│   ├── git_sync.py          # GitHub clone / pull│   ├── scanner.py           # 扫描 Markdown 文件│   ├── parser.py            # Obsidian Markdown 清洗│   ├── wiki_builder.py      # 调用 LLM 生成 Wiki│   ├── fts.py               # SQLite FTS5 检索│   ├── schemas.py           # Pydantic 模型│   ├── prompts.py           # LLM 提示词│   └── utils.py             # 通用工具├── data/│   ├── repo/                # GitHub 仓库 clone 到这里│   ├── wiki/                # 生成后的 Wiki Markdown│   ├── state.json           # 文件 hash 状态│   └── wiki.db              # SQLite FTS5 数据库├── .env.example├── requirements.txt├── Dockerfile├── docker-compose.yml└── README.md
```

---

## 六、环境变量设计

创建 `.env.example`：

```
# GitHub 仓库GITHUB_REPO_URL=https://github.com/yourname/your-obsidian-repo.gitGITHUB_BRANCH=mainGITHUB_TOKEN=# 本地路径LOCAL_REPO_PATH=/app/data/repoWIKI_PATH=/app/data/wikiDB_PATH=/app/data/wiki.dbSTATE_PATH=/app/data/state.json# API 鉴权API_KEY=change-me# LLM 配置，兼容 OpenAI / New API / MiMo / Ollama 网关OPENAI_BASE_URL=http://your-openai-compatible-endpoint/v1OPENAI_API_KEY=your-api-keyOPENAI_MODEL=your-model-name# 同步范围INCLUDE_DIRS=博客,技术笔记,项目记录EXCLUDE_DIRS=.git,.obsidian,.trash,仓库/截图EXCLUDE_EXTS=.png,.jpg,.jpeg,.gif,.webp,.mp4,.zip,.pdf# LLM 处理限制MAX_CHARS_PER_FILE=12000
```

说明：

```
INCLUDE_DIRS 为空时，默认扫描全部目录。EXCLUDE_DIRS 用于排除 Obsidian 配置、Git、截图目录等。EXCLUDE_EXTS 用于排除图片、视频、压缩包等非文本文件。
```

---

## 七、API 设计

### 1. 健康检查

```
GET /health
```

返回：

```
{  "status": "ok"}
```

---

### 2. 同步并生成 Wiki

```
POST /syncHeader: X-API-Key: change-me
```

流程：

```
1. clone 或 pull GitHub 仓库2. 扫描 Markdown 文件3. 计算文件 hash4. 只处理新增或修改过的文件5. 清洗 Markdown6. 调用 LLM 生成 Source Summary7. 写入 data/wiki8. 重建 SQLite FTS5 索引
```

返回：

```
{  "status": "ok",  "git": {    "status": "pulled",    "commit": "abc123"  },  "files_total": 120,  "files_changed": 8,  "wiki_generated": 8,  "errors": []}
```

---

### 3. 搜索 Wiki

```
POST /searchHeader: X-API-Key: change-meContent-Type: application/json
```

请求：

```
{  "query": "RAG怎么搭建",  "top_k": 5}
```

返回：

```
{  "query": "RAG怎么搭建",  "results": [    {      "title": "RAG 搭建记录",      "source_path": "技术笔记/RAG搭建.md",      "wiki_path": "技术笔记__RAG搭建__abc123.md",      "snippet": "...相关内容..."    }  ]}
```

---

### 4. 读取指定 Wiki 页面

```
POST /pageHeader: X-API-Key: change-meContent-Type: application/json
```

请求：

```
{  "wiki_path": "技术笔记__RAG搭建__abc123.md"}
```

返回：

```
{  "wiki_path": "技术笔记__RAG搭建__abc123.md",  "content": "# RAG 搭建记录\n..."}
```

---

### 5. 重新建立全文索引

```
POST /reindexHeader: X-API-Key: change-me
```

作用：

```
不重新调用 LLM，只重新扫描 data/wiki 并建立 SQLite FTS5 索引。
```

---

## 八、数据处理逻辑

### 1. GitHub 同步

`git_sync.py`

要求：

```
如果 LOCAL_REPO_PATH 不存在，则 git clone。如果已经存在，则 git pull。支持公开仓库。支持 GITHUB_TOKEN 拉取私有仓库。支持指定 branch。
```

函数：

```
def clone_or_pull() -> dict:    ...
```

返回：

```
{    "status": "cloned" | "pulled",    "commit": "当前 commit hash"}
```

---

### 2. 文件扫描

`scanner.py`

扫描规则：

```
只扫描 .md 文件跳过 EXCLUDE_DIRS跳过 EXCLUDE_EXTS如果 INCLUDE_DIRS 非空，只扫描这些顶层目录
```

返回：

```
[    {        "absolute_path": "/app/data/repo/博客/xxx.md",        "relative_path": "博客/xxx.md",        "size": 12345,        "modified_at": 1234567890,        "sha256": "..."    }]
```

---

### 3. 状态记录

`state.json`

结构：

```
{  "博客/xxx.md": {    "sha256": "abc123",    "wiki_path": "博客__xxx__abc123.md",    "updated_at": "2026-05-01T12:00:00"  }}
```

用途：

```
避免每次同步都重新调用 LLM。只有文件 hash 变化时才重新生成 Wiki。
```

---

### 4. Markdown 解析

`parser.py`

需要处理：

```
YAML frontmatterObsidian wiki 链接Obsidian 图片嵌入Markdown 图片标签一级标题
```

清洗规则：

```
![[xxx.png]] 删除![alt](xxx.png) 删除[[A|B]] 转成 B[[A]] 转成 Afrontmatter 保留为 metadata#tag 提取为 tags
```

返回：

```
{    "title": "文章标题",    "text": "清洗后的正文",    "tags": ["AI", "RAG"],    "metadata": {},    "source_path": "博客/xxx.md"}
```

标题提取优先级：

```
frontmatter.title一级标题文件名
```

---

## 九、LLM Wiki 生成规则

### Source Summary 输出格式

每篇原始笔记生成一个对应 Wiki 页面。

格式：

```
# 标题## 来源- source_path: 原始路径- tags: 标签## 核心摘要## 关键概念## 重要细节## 可复用观点 / 方法## 相关主题## 待补充问题
```

---

### LLM Prompt

`prompts.py`

```
SOURCE_SUMMARY_PROMPT = """你是用户的个人知识库整理助手。请把下面这篇 Obsidian Markdown 笔记整理成一张 Source Summary 卡片。你的目标不是重写文章，而是把它整理成后续 AI 容易检索、理解和复用的个人 Wiki 页面。要求：1. 保留原文的核心观点和具体信息。2. 不要编造原文不存在的事实。3. 不要过度美化。4. 如果是技术笔记，重点提取：目标、步骤、命令、错误、解决方法、结论。5. 如果是作品分析，重点提取：作品名、人物、主题、情绪判断、核心观点。6. 如果是项目记录，重点提取：项目目标、技术栈、当前状态、问题、下一步。7. 输出 Markdown。8. 必须使用以下结构：# {title}## 来源- source_path: {source_path}- tags: {tags}## 核心摘要## 关键概念## 重要细节## 可复用观点 / 方法## 相关主题## 待补充问题原文如下：{text}"""
```

---

## 十、SQLite FTS5 检索

`fts.py`

要求：

```
使用 SQLite FTS5 建立全文索引。索引 data/wiki 下所有 .md 文件。搜索返回 title、wiki_path、snippet。
```

表结构：

```
CREATE VIRTUAL TABLE IF NOT EXISTS wiki_ftsUSING fts5(title, wiki_path, source_path, content);
```

基础函数：

```
def init_db():    ...def rebuild_index():    ...def search(query: str, top_k: int = 5) -> list[dict]:    ...
```

注意：

```
第一版可以先用 SQLite FTS5 原生 MATCH。如果中文检索效果不够好，第二版再加 jieba 分词预处理。
```

---

## 十一、FastAPI 实现要求

`main.py`

需要实现：

```
GET /healthPOST /syncPOST /searchPOST /pagePOST /reindex
```

所有除 `/health` 外的接口必须校验：

```
X-API-Key
```

错误时返回：

```
{  "detail": "Unauthorized"}
```

---

## 十二、Docker 部署

### requirements.txt

```
fastapiuvicorn[standard]python-dotenvGitPythonopenaipython-frontmatterpydantic
```

---

### Dockerfile

```
FROM python:3.11-slimWORKDIR /appRUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*COPY requirements.txt .RUN pip install --no-cache-dir -r requirements.txtCOPY app ./appENV PYTHONPATH=/appCMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

### docker-compose.yml

```
services:  obsidian-llm-wiki:    build: .    container_name: obsidian-llm-wiki    ports:      - "8000:8000"    env_file:      - .env    volumes:      - ./data:/app/data    restart: unless-stopped
```

---

## 十三、README 需要包含的命令

启动：

```
docker compose up -d --build
```

健康检查：

```
curl http://localhost:8000/health
```

同步：

```
curl -X POST http://localhost:8000/sync \  -H "X-API-Key: change-me"
```

搜索：

```
curl -X POST http://localhost:8000/search \  -H "Content-Type: application/json" \  -H "X-API-Key: change-me" \  -d '{"query":"RAG怎么搭建","top_k":5}'
```

读取页面：

```
curl -X POST http://localhost:8000/page \  -H "Content-Type: application/json" \  -H "X-API-Key: change-me" \  -d '{"wiki_path":"xxx.md"}'
```

---

## 十四、VCP 接入方式

后续 VCP 可以把本服务注册为工具：

```
{  "name": "personal_wiki_search",  "description": "搜索用户的个人 Obsidian LLM Wiki，适合查询技术笔记、博客草稿、项目记录、作品分析和个人知识。",  "method": "POST",  "endpoint": "http://your-server:8000/search",  "headers": {    "X-API-Key": "change-me",    "Content-Type": "application/json"  },  "input_schema": {    "query": "string",    "top_k": "integer"  }}
```

典型调用流程：

```
用户提出问题↓VCP 判断需要个人知识↓调用 personal_wiki_search↓拿到相关 Wiki 摘要↓交给 LLM 综合回答
```

---

## 十五、开发优先级

### P0：必须完成

```
项目骨架.env 配置GitHub clone / pullMarkdown 扫描Markdown 清洗LLM 生成 Source Summary保存 Wiki MarkdownSQLite FTS5 索引/search/pageDocker ComposeREADME
```

### P1：优化

```
state.json 增量更新中文搜索优化错误日志只处理少量文件的 debug 模式
```

### P2：未来扩展

```
GitHub Webhook向量检索混合检索VCP 工具配置自动生成/ask 接口概念页自动生成作品页自动生成写作风格库
```

---

## 十六、验收标准

项目完成后必须满足：

```
1. docker compose up -d --build 可以启动2. GET /health 返回 ok3. POST /sync 能从 GitHub 拉取 Obsidian 笔记4. 能排除 .obsidian、.git、仓库/截图5. 能生成 data/wiki/*.md6. 能生成 data/wiki.db7. POST /search 能搜到 Wiki 内容8. POST /page 能读取指定 Wiki 页面9. 支持 X-API-Key10. README 有完整运行说明
```