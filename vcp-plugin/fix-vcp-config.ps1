Write-Host "=== LLM Wiki VCP 配置修复脚本 ===" -ForegroundColor Cyan
Write-Host ""

$vcpRoot = "h:\AI-code\Vcp-system\back\VCPToolBox"

# 1. 修复 config.env 中的 VarToolList
Write-Host "[1/3] 修复 VarToolList 配置..." -ForegroundColor Yellow
$configPath = Join-Path $vcpRoot "config.env"
$configContent = Get-Content $configPath -Raw -Encoding UTF8

if ($configContent -match 'VarToolList=supertool\.txt,LLMWikiSearch,LLMWikiPage') {
    $configContent = $configContent -replace 'VarToolList=supertool\.txt,LLMWikiSearch,LLMWikiPage', 'VarToolList=supertool.txt'
    Set-Content -Path $configPath -Value $configContent -Encoding UTF8 -NoNewline
    Write-Host "  OK: VarToolList 已修复为 'supertool.txt'" -ForegroundColor Green
} elseif ($configContent -match 'VarToolList=supertool\.txt') {
    Write-Host "  SKIP: VarToolList 已经是正确的值" -ForegroundColor DarkGray
} else {
    Write-Host "  WARN: 未找到 VarToolList 配置，请手动检查" -ForegroundColor Red
}

# 2. 更新 supertool.txt，添加 LLMWiki 工具描述占位符
Write-Host "[2/3] 更新 supertool.txt 添加 LLMWiki 工具描述..." -ForegroundColor Yellow
$supertoolPath = Join-Path $vcpRoot "TVStxt\supertool.txt"
$supertoolContent = Get-Content $supertoolPath -Raw -Encoding UTF8

$llmWikiBlock = @"

## LLM Wiki 个人知识库检索工具
{{VCPLLMWiki}}
"@

if ($supertoolContent -notmatch 'VCPLLMWiki') {
    $supertoolContent = $supertoolContent.TrimEnd() + "`n" + $llmWikiBlock
    Set-Content -Path $supertoolPath -Value $supertoolContent -Encoding UTF8 -NoNewline
    Write-Host "  OK: 已添加 LLMWiki 工具描述到 supertool.txt" -ForegroundColor Green
} else {
    Write-Host "  SKIP: supertool.txt 已包含 LLMWiki 描述" -ForegroundColor DarkGray
}

# 3. 验证插件文件完整性
Write-Host "[3/3] 验证插件文件..." -ForegroundColor Yellow
$pluginDir = Join-Path $vcpRoot "Plugin\LLMWiki"
$manifestPath = Join-Path $pluginDir "plugin-manifest.json"
$jsPath = Join-Path $pluginDir "LLMWiki.js"

if ((Test-Path $manifestPath) -and ((Get-Item $manifestPath).Length -gt 100)) {
    Write-Host "  OK: plugin-manifest.json 存在且非空" -ForegroundColor Green
} else {
    Write-Host "  ERROR: plugin-manifest.json 缺失或为空！" -ForegroundColor Red
    Write-Host "  请手动复制: h:\AI-code\llmwiki\vcp-plugin\LLMWiki\ -> $pluginDir\" -ForegroundColor Red
}

if ((Test-Path $jsPath) -and ((Get-Item $jsPath).Length -gt 100)) {
    Write-Host "  OK: LLMWiki.js 存在且非空" -ForegroundColor Green
} else {
    Write-Host "  ERROR: LLMWiki.js 缺失或为空！" -ForegroundColor Red
    Write-Host "  请手动复制: h:\AI-code\llmwiki\vcp-plugin\LLMWiki\ -> $pluginDir\" -ForegroundColor Red
}

# 4. 验证 config.env 中的 LLMWiki 环境变量
Write-Host ""
Write-Host "[验证] 检查 LLMWiki 环境变量..." -ForegroundColor Yellow
if ($configContent -match 'LLMWIKI_BASE_URL=') {
    Write-Host "  OK: LLMWIKI_BASE_URL 已配置" -ForegroundColor Green
} else {
    Write-Host "  WARN: LLMWIKI_BASE_URL 未配置！" -ForegroundColor Red
}
if ($configContent -match 'LLMWIKI_API_KEY=') {
    Write-Host "  OK: LLMWIKI_API_KEY 已配置" -ForegroundColor Green
} else {
    Write-Host "  WARN: LLMWIKI_API_KEY 未配置！" -ForegroundColor Red
}

Write-Host ""
Write-Host "=== 修复完成 ===" -ForegroundColor Cyan
Write-Host "请重启 VCP 使配置生效。" -ForegroundColor Yellow
