# LLM Wiki 接入 VCP 系统详细教程

## 前置条件

### 1. 环境要求

| 组件 | 要求 | 说明 |
|------|------|------|
| Node.js | ≥ 16.x | VCP 插件运行时 |
| Docker | 已安装 | LLM Wiki 服务运行环境 |
| VCP 系统 | 已部署运行 | `Vcp-system/back/VCPToolBox/` |
| LLM Wiki | 已部署运行 | 本项目，通过 Docker Compose 启动 |

### 2. 确认 LLM Wiki 服务可用

在接入 VCP 之前，确保 LLM Wiki 服务正常运行：

```bash
# 健康检查
curl http://localhost:8000/health
# 预期返回: {"status":"ok"}

# 搜索测试
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -H "X-API-Key: llmwiki-secret-2026" \
  -d '{"query":"测试","top_k":3}'
```

如果以上两个请求都正常返回，说明 LLM Wiki 服务已就绪。

---

## 接入步骤

### 第一步：复制插件文件

将本项目中的 VCP 插件复制到 VCP 的插件目录：

```bash
# 源目录
llmwiki/vcp-plugin/LLMWiki/

# 目标目录（VCP 插件目录）
Vcp-system/back/VCPToolBox/Plugin/LLMWiki/
```

复制后的目录结构：

```
Vcp-system/back/VCPToolBox/Plugin/LLMWiki/
├── plugin-manifest.json    # 插件声明文件
└── LLMWiki.js              # 插件入口脚本
```

**Windows 手动操作：**

1. 打开文件资源管理器
2. 进入 `H:\AI-code\llmwiki\vcp-plugin\LLMWiki\`
3. 复制 `plugin-manifest.json` 和 `LLMWiki.js`
4. 粘贴到 `H:\AI-code\Vcp-system\back\VCPToolBox\Plugin\LLMWiki\`

---

### 第二步：配置环境变量

打开 VCP 的 `config.env` 文件：

```
Vcp-system/back/VCPToolBox/config.env
```

#### 2.1 添加 LLM Wiki 环境变量

在 `[通用插件API密钥]` 区域末尾添加：

```env
# LLM Wiki 知识中转平台
LLMWIKI_BASE_URL=http://localhost:8000
LLMWIKI_API_KEY=llmwiki-secret-2026
```

**说明：**

| 变量名 | 值 | 说明 |
|--------|-----|------|
| `LLMWIKI_BASE_URL` | `http://localhost:8000` | LLM Wiki 服务地址。如果 LLM Wiki 部署在其他机器，改为对应 IP |
| `LLMWIKI_API_KEY` | `llmwiki-secret-2026` | LLM Wiki 的 API 鉴权密钥，与 `.env` 中的 `API_KEY` 一致 |

> **如果 LLM Wiki 和 VCP 部署在同一台机器**：使用 `http://localhost:8000`
> **如果 LLM Wiki 部署在其他服务器**：使用 `http://<服务器IP>:8000`

#### 2.2 启用插件工具

找到 `VarToolList` 配置行，添加 LLM Wiki 的工具：

```env
# 修改前
VarToolList=supertool.txt

# 修改后（在原有基础上追加 LLMWikiSearch 和 LLMWikiPage）
VarToolList=supertool.txt,LLMWikiSearch,LLMWikiPage
```

> **注意**：如果你的 `VarToolList` 使用的是 `supertool.txt` 文件引用方式，也可以将工具名写入该文件中。

**或者**，如果你想把 LLM Wiki 工具写入 `supertool.txt` 文件：

打开 `Vcp-system/back/VCPToolBox/supertool.txt`，在末尾追加：

```
{{LLMWikiSearch}}
{{LLMWikiPage}}
```

---

### 第三步：重启 VCP 服务

配置完成后，重启 VCP 使插件生效：

```bash
# 进入 VCP 后端目录
cd Vcp-system/back/VCPToolBox

# 如果使用 PM2
pm2 restart all

# 如果直接运行
# 停止当前进程后重新启动
node server.js
```

**验证插件是否加载成功：**

查看 VCP 控制台日志，应该能看到类似输出：

```
[PluginManager] Plugin "LLMWiki" loaded successfully.
```

如果看到错误信息，常见原因：
- `LLMWIKI_BASE_URL` 或 `LLMWIKI_API_KEY` 未配置
- LLM Wiki 服务未启动
- 网络不通（检查防火墙/端口）

---

### 第四步：测试调用

#### 4.1 通过 VCP 前端测试

在 VCP 的聊天界面中，对 AI 说：

```
帮我搜索一下指针相关的笔记
```

AI 应该会自动生成工具调用指令：

```
<<<[TOOL_REQUEST]>>>
maid:「始」Nova「末」
tool_name:「始」LLMWikiSearch「末」,
query:「始」指针「末」,
top_k:「始」5「末」
<<<[END_TOOL_REQUEST]>>>
```

VCP 会自动执行该调用并返回搜索结果。

#### 4.2 查看完整页面

在搜索结果返回后，AI 可能会自动调用 `LLMWikiPage` 获取完整内容：

```
<<<[TOOL_REQUEST]>>>
maid:「始」Nova「末」
tool_name:「始」LLMWikiPage「末」,
wiki_path:「始」cs公开课__c__指针__a17331ba.md「末」
<<<[END_TOOL_REQUEST]>>>
```

#### 4.3 调试模式

如果工具调用没有正常工作，开启 VCP 调试模式查看详细日志：

```env
# 在 config.env 中设置
DebugMode=true
```

重启 VCP 后，控制台会输出插件执行的详细过程，包括：
- 环境变量注入情况
- 插件进程启动命令
- stdin/stdout 数据
- 错误堆栈信息

---

## 工作原理

### 插件加载流程

```
VCP 启动
  ↓
PluginManager 扫描 Plugin/ 目录
  ↓
读取每个插件的 plugin-manifest.json
  ↓
解析 configSchema，从 config.env 注入环境变量
  ↓
注册工具名（commandIdentifier）到工具映射表
  ↓
将工具描述注入到 AI 的系统提示词中
```

### 工具调用流程

```
用户发送消息给 AI
  ↓
AI 判断需要查询知识库
  ↓
AI 输出 TOOL_REQUEST 指令
  ↓
VCP server.js 解析 TOOL_REQUEST，提取 tool_name 和参数
  ↓
PluginManager.executePlugin("LLMWiki", params)
  ↓
启动子进程: node LLMWiki.js
  ↓
通过 stdin 将参数 JSON 传入插件
  ↓
插件调用 LLM Wiki HTTP API (POST /search 或 POST /page)
  ↓
插件通过 stdout 返回结果 JSON
  ↓
VCP 将结果格式化后注入上下文
  ↓
AI 基于搜索结果生成回答
```

### 环境变量注入机制

```
config.env 中的 LLMWIKI_BASE_URL 和 LLMWIKI_API_KEY
  ↓
PluginManager._getPluginConfig() 读取 configSchema
  ↓
匹配 configSchema 中声明的变量名
  ↓
注入到子进程的 process.env
  ↓
插件通过 process.env.LLMWIKI_BASE_URL 读取
```

---

## 插件文件说明

### plugin-manifest.json

```json
{
  "manifestVersion": "1.0.0",
  "name": "LLMWiki",                          // 插件唯一标识
  "displayName": "LLM Wiki 知识库检索",          // 显示名称
  "version": "1.0.0",
  "description": "连接个人 Obsidian LLM Wiki...", // 插件描述
  "author": "yumoni",
  "pluginType": "synchronous",                 // 同步插件（等待结果返回）
  "entryPoint": {
    "type": "nodejs",
    "command": "node LLMWiki.js"               // 入口命令
  },
  "communication": {
    "protocol": "stdio",                       // 通过 stdin/stdout 通信
    "timeout": 30000                           // 超时时间 30 秒
  },
  "configSchema": {                            // 声明需要的环境变量
    "LLMWIKI_BASE_URL": "string",
    "LLMWIKI_API_KEY": "string"
  },
  "capabilities": {
    "invocationCommands": [                    // 工具定义
      {
        "commandIdentifier": "LLMWikiSearch",  // 工具名（用于 TOOL_REQUEST）
        "description": "搜索知识库...",          // AI 看到的工具说明
        "example": "<<<[TOOL_REQUEST]>>>..."   // 调用示例
      },
      {
        "commandIdentifier": "LLMWikiPage",
        "description": "读取 Wiki 页面...",
        "example": "<<<[TOOL_REQUEST]>>>=..."
      }
    ]
  }
}
```

### LLMWiki.js

插件入口脚本的工作流程：

```
1. 从 stdin 读取 JSON 参数
2. 解析 action（search 或 page）
3. 从 process.env 读取 LLMWIKI_BASE_URL 和 LLMWIKI_API_KEY
4. 调用 LLM Wiki 的 /search 或 /page API
5. 将结果格式化为易读的 Markdown
6. 通过 stdout 输出 JSON 结果
```

**输出格式：**

成功时：
```json
{
  "status": "success",
  "result": "### LLM Wiki 搜索结果 (共 3 条)\n\n1. **标题**\n..."
}
```

失败时：
```json
{
  "status": "error",
  "error": "LLM Wiki Error: 具体错误信息"
}
```

---

## 故障排查

### 问题 1：工具调用无响应

**现象**：AI 生成了 TOOL_REQUEST 但没有返回结果

**排查**：
1. 确认 LLM Wiki 服务正在运行：`curl http://localhost:8000/health`
2. 确认环境变量已配置：检查 `config.env` 中的 `LLMWIKI_BASE_URL`
3. 确认 VCP 已重启：修改 `config.env` 后必须重启
4. 开启调试模式：`DebugMode=true`，查看控制台输出

### 问题 2：插件加载失败

**现象**：日志显示 `Plugin "LLMWiki" not found`

**排查**：
1. 确认文件路径正确：`Vcp-system/back/VCPToolBox/Plugin/LLMWiki/`
2. 确认 `plugin-manifest.json` 格式正确（无多余逗号、引号等）
3. 确认 `LLMWiki.js` 文件存在

### 问题 3：连接超时

**现象**：插件执行超时（30秒）

**排查**：
1. 检查 LLM Wiki 服务是否响应慢（可能正在同步）
2. 如果网络延迟高，可在 `plugin-manifest.json` 中增大 `timeout` 值
3. 检查防火墙是否放行 8000 端口

### 问题 4：搜索结果为空

**现象**：插件正常执行但返回"未找到相关内容"

**排查**：
1. 确认已经执行过同步：`POST /sync`
2. 确认索引已建立：`POST /reindex`
3. 检查 `data/wiki/` 目录是否有 `.md` 文件

---

## 进阶配置

### 修改超时时间

如果笔记量大，搜索响应较慢，可以增大超时：

```json
"communication": {
    "protocol": "stdio",
    "timeout": 60000
}
```

### 修改默认搜索数量

编辑 `LLMWiki.js` 中的默认值：

```javascript
const topK = parseInt(data.top_k, 10) || 5;  // 改为你想要的默认值
```

### 添加到特定 Agent

如果你只想让某个 Agent 使用 LLM Wiki，可以在该 Agent 的配置文件（如 `Nova.txt`）中添加工具说明，而不是在全局 `VarToolList` 中启用。

### 添加到 toolbox_map.json（可选）

如果想让 LLM Wiki 工具出现在管理面板的工具分类中，编辑：

```
Vcp-system/back/VCPToolBox/toolbox_map.json
```

在 `SearchToolBox` 分类中添加：

```json
{
  "SearchToolBox": {
    "description": "搜索与信息检索",
    "tools": [
      "GoogleSearch",
      "DuckDuckGoSearch",
      "LLMWikiSearch",
      "LLMWikiPage"
    ]
  }
}
```

---

## 快速检查清单

完成接入后，按以下顺序验证：

- [ ] `LLM Wiki` 服务正在运行（`curl http://localhost:8000/health` 返回 ok）
- [ ] 插件文件已复制到 `Plugin/LLMWiki/` 目录
- [ ] `config.env` 中配置了 `LLMWIKI_BASE_URL` 和 `LLMWIKI_API_KEY`
- [ ] `config.env` 中的 `VarToolList` 包含 `LLMWikiSearch` 和 `LLMWikiPage`
- [ ] VCP 已重启
- [ ] 在 VCP 聊天中测试搜索功能正常返回结果
