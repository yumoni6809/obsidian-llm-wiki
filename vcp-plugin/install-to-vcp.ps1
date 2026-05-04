$srcDir = "$PSScriptRoot\LLMWiki"
$dstDir = "h:\AI-code\Vcp-system\back\VCPToolBox\Plugin\LLMWiki"

if (-not (Test-Path $dstDir)) {
    New-Item -ItemType Directory -Path $dstDir -Force | Out-Null
}

Copy-Item -Path "$srcDir\plugin-manifest.json" -Destination "$dstDir\plugin-manifest.json" -Force
Copy-Item -Path "$srcDir\LLMWiki.js" -Destination "$dstDir\LLMWiki.js" -Force

Write-Host "Done! Files copied to: $dstDir" -ForegroundColor Green
Write-Host "  - plugin-manifest.json" -ForegroundColor Cyan
Write-Host "  - LLMWiki.js" -ForegroundColor Cyan
Write-Host ""
Write-Host "Please restart VCP to apply changes." -ForegroundColor Yellow
