Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  LLMWiki 插件 Debug 诊断脚本" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

$vcpRoot = "h:\AI-code\Vcp-system\back\VCPToolBox"
$allOk = $true

# 1. 检查 VCP 进程状态
Write-Host "[1/7] 检查 VCP 进程状态..." -ForegroundColor Yellow
$nodeProcs = Get-Process -Name "node" -ErrorAction SilentlyContinue | Where-Object {
    (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)").CommandLine -match "server\.js|VCPToolBox"
}
if ($nodeProcs) {
    $count = @($nodeProcs).Count
    Write-Host "  发现 $count 个 VCP server.js 进程:" -ForegroundColor $(if($count -gt 1){"Red"}else{"Green"})
    foreach ($p in $nodeProcs) {
        $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)").CommandLine
        Write-Host "    PID $($p.Id) | 启动时间: $($p.StartTime) | $cmd" -ForegroundColor $(if($count -gt 1){"Red"}else{"Gray"})
    }
    if ($count -gt 1) {
        Write-Host "  WARNING: 多个 server.js 进程可能导致端口冲突和行为异常！" -ForegroundColor Red
        $allOk = $false
    }
} else {
    Write-Host "  未发现 VCP server.js 进程" -ForegroundColor Red
    $allOk = $false
}

# 2. 检查 config.env 中的 VarToolList
Write-Host ""
Write-Host "[2/7] 检查 VarToolList 配置..." -ForegroundColor Yellow
$configPath = Join-Path $vcpRoot "config.env"
$configContent = Get-Content $configPath -Raw -Encoding UTF8
$vtlMatch = [regex]::Match($configContent, 'VarToolList=(.+)')
if ($vtlMatch.Success) {
    $vtlValue = $vtlMatch.Groups[1].Value.Trim()
    Write-Host "  VarToolList = '$vtlValue'" -ForegroundColor Gray
    if ($vtlValue -eq 'supertool.txt') {
        Write-Host "  OK: VarToolList 配置正确" -ForegroundColor Green
    } else {
        Write-Host "  ERROR: VarToolList 值不正确！应为 'supertool.txt'" -ForegroundColor Red
        $allOk = $false
    }
} else {
    Write-Host "  ERROR: 未找到 VarToolList 配置" -ForegroundColor Red
    $allOk = $false
}

# 3. 检查 supertool.txt 内容
Write-Host ""
Write-Host "[3/7] 检查 supertool.txt 内容..." -ForegroundColor Yellow
$stPath = Join-Path $vcpRoot "TVStxt\supertool.txt"
if (Test-Path $stPath) {
    $stContent = Get-Content $stPath -Raw -Encoding UTF8
    $hasCorrectToolName = $stContent -match 'tool_name:「始」LLMWiki「末」'
    $hasOldToolName = $stContent -match 'LLMWikiSearch「末」|LLMWikiPage「末」'
    $hasPlaceholder = $stContent -match '\{\{VCPLLMWiki\}\}'
    
    if ($hasCorrectToolName) {
        Write-Host "  OK: supertool.txt 包含正确的 tool_name: LLMWiki" -ForegroundColor Green
    } else {
        Write-Host "  ERROR: supertool.txt 中未找到正确的 tool_name 格式" -ForegroundColor Red
        $allOk = $false
    }
    if ($hasOldToolName) {
        Write-Host "  WARNING: supertool.txt 仍包含旧的 tool_name 格式(LLMWikiSearch/LLMWikiPage)" -ForegroundColor Red
        $allOk = $false
    }
    if ($hasPlaceholder) {
        Write-Host "  WARNING: supertool.txt 包含未展开的 {{VCPLLMWiki}} 占位符" -ForegroundColor Red
        $allOk = $false
    }
    Write-Host "  文件大小: $((Get-Item $stPath).Length) 字节" -ForegroundColor Gray
} else {
    Write-Host "  ERROR: supertool.txt 文件不存在！" -ForegroundColor Red
    $allOk = $false
}

# 4. 检查插件文件
Write-Host ""
Write-Host "[4/7] 检查插件文件..." -ForegroundColor Yellow
$pluginDir = Join-Path $vcpRoot "Plugin\LLMWiki"
$manifestPath = Join-Path $pluginDir "plugin-manifest.json"
$jsPath = Join-Path $pluginDir "LLMWiki.js"

if (Test-Path $manifestPath) {
    $manifestSize = (Get-Item $manifestPath).Length
    if ($manifestSize -gt 500) {
        $mfContent = Get-Content $manifestPath -Raw -Encoding UTF8
        $mfJson = $mfContent | ConvertFrom-Json
        Write-Host "  OK: plugin-manifest.json ($manifestSize bytes)" -ForegroundColor Green
        Write-Host "    name: $($mfJson.name)" -ForegroundColor Gray
        Write-Host "    pluginType: $($mfJson.pluginType)" -ForegroundColor Gray
        Write-Host "    commands: $($mfJson.capabilities.invocationCommands.Count)" -ForegroundColor Gray
        
        if ($mfJson.name -ne "LLMWiki") {
            Write-Host "  ERROR: 插件 name 不是 'LLMWiki'!" -ForegroundColor Red
            $allOk = $false
        }
    } else {
        Write-Host "  ERROR: plugin-manifest.json 文件过小 ($manifestSize bytes)，可能为空" -ForegroundColor Red
        $allOk = $false
    }
} else {
    Write-Host "  ERROR: plugin-manifest.json 不存在！" -ForegroundColor Red
    $allOk = $false
}

if (Test-Path $jsPath) {
    $jsSize = (Get-Item $jsPath).Length
    if ($jsSize -gt 500) {
        Write-Host "  OK: LLMWiki.js ($jsSize bytes)" -ForegroundColor Green
    } else {
        Write-Host "  ERROR: LLMWiki.js 文件过小 ($jsSize bytes)" -ForegroundColor Red
        $allOk = $false
    }
} else {
    Write-Host "  ERROR: LLMWiki.js 不存在！" -ForegroundColor Red
    $allOk = $false
}

# 5. 检查环境变量
Write-Host ""
Write-Host "[5/7] 检查 LLMWiki 环境变量..." -ForegroundColor Yellow
$hasUrl = $configContent -match 'LLMWIKI_BASE_URL=(.+)'
$hasKey = $configContent -match 'LLMWIKI_API_KEY=(.+)'
if ($hasUrl) {
    $urlVal = $matches[1].Trim()
    Write-Host "  OK: LLMWIKI_BASE_URL = $urlVal" -ForegroundColor Green
} else {
    Write-Host "  ERROR: LLMWIKI_BASE_URL 未配置" -ForegroundColor Red
    $allOk = $false
}
if ($hasKey) {
    Write-Host "  OK: LLMWIKI_API_KEY 已配置" -ForegroundColor Green
} else {
    Write-Host "  ERROR: LLMWIKI_API_KEY 未配置" -ForegroundColor Red
    $allOk = $false
}

# 6. 测试 LLM Wiki 服务可达性
Write-Host ""
Write-Host "[6/7] 测试 LLM Wiki 服务..." -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod -Uri http://localhost:8000/health -Method Get -TimeoutSec 5
    if ($health.status -eq "ok") {
        Write-Host "  OK: LLM Wiki 服务运行正常" -ForegroundColor Green
    } else {
        Write-Host "  WARNING: LLM Wiki 服务返回异常状态" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  ERROR: LLM Wiki 服务不可达 - $($_.Exception.Message)" -ForegroundColor Red
    $allOk = $false
}

# 7. 测试 Node.js 插件脚本
Write-Host ""
Write-Host "[7/7] 测试 LLMWiki.js 脚本..." -ForegroundColor Yellow
$env:LLMWIKI_BASE_URL = "http://localhost:8000"
$env:LLMWIKI_API_KEY = "llmwiki-secret-2026"
$testInput = '{"action":"search","query":"C语言指针","top_k":2}'
try {
    $testResult = $testInput | node $jsPath 2>&1
    $testJson = $testResult | ConvertFrom-Json -ErrorAction SilentlyContinue
    if ($testJson.status -eq "success") {
        Write-Host "  OK: 插件脚本执行成功" -ForegroundColor Green
        $resultPreview = $testJson.result.Substring(0, [Math]::Min(100, $testJson.result.Length))
        Write-Host "  结果预览: $resultPreview..." -ForegroundColor Gray
    } elseif ($testJson.status -eq "error") {
        Write-Host "  ERROR: 插件脚本返回错误: $($testJson.error)" -ForegroundColor Red
        $allOk = $false
    } else {
        Write-Host "  WARNING: 插件脚本返回未知格式: $testResult" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  ERROR: 插件脚本执行失败: $($_.Exception.Message)" -ForegroundColor Red
    $allOk = $false
}

# 总结
Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
if ($allOk) {
    Write-Host "  诊断结果: 全部通过！请重启 VCP 测试。" -ForegroundColor Green
} else {
    Write-Host "  诊断结果: 发现问题，请查看上方日志。" -ForegroundColor Red
}
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "建议操作:" -ForegroundColor Yellow
Write-Host "  1. 关闭 VCP 前端 (Electron 窗口)" -ForegroundColor White
Write-Host "  2. 终止所有旧的 server.js 进程:" -ForegroundColor White
Write-Host "     Get-Process node | Where-Object { (Get-CimInstance Win32_Process -Filter `"ProcessId=`$(`$_.Id)`").CommandLine -match 'server\.js' } | Stop-Process -Force" -ForegroundColor Gray
Write-Host "  3. 重新启动 VCP" -ForegroundColor White
