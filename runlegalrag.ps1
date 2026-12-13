# Bật toàn bộ hệ thống trên máy này: máy chủ LM Studio, model Qwen, rồi trang web, và mở trình duyệt.
# Cách chạy (từ bất kỳ thư mục nào):
#   powershell -ExecutionPolicy Bypass -File .\runlegalrag.ps1
#   powershell -ExecutionPolicy Bypass -File .\runlegalrag.ps1 -NoEmbedding    # chỉ tìm theo từ khóa, nhẹ hơn khoảng 1 GB
#   powershell -ExecutionPolicy Bypass -File .\runlegalrag.ps1 -NoBrowser      # không tự mở trình duyệt
# Tắt: Ctrl+C trong cửa sổ này. Model vẫn nằm trong LM Studio; muốn giải phóng RAM thì chạy
#   & "$env:USERPROFILE\.lmstudio\bin\lms.exe" unload --all
param(
    [switch]$NoEmbedding,
    [switch]$NoBrowser,
    [int]$Port = 8000
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
[Console]::OutputEncoding = [Text.Encoding]::UTF8

function Write-Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Stop-Run($text) { Write-Host "LỖI: $text" -ForegroundColor Red; exit 1 }
function Get-FreeGB { [math]::Round((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory / 1MB, 1) }
function Test-Url($url) {
    try { Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3 | Out-Null; return $true } catch { return $false }
}

# ---- 1. Môi trường Python
Write-Step 'Kiểm tra môi trường'
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) {
    Stop-Run 'Chưa có .venv. Làm theo mục "Cài đặt trên máy mới" trong TIEN_DO.md trước.'
}
$cfg = Get-Content -Raw -Encoding UTF8 'config\llm.json' | ConvertFrom-Json
$baseUrl = if ($env:LEGALRAG_LLM_URL) { $env:LEGALRAG_LLM_URL } else { $cfg.base_url }
$model = $cfg.model
# Thiết lập nạp lấy từ config/llm.json: context, số lớp đưa lên GPU (lms nhận tỉ lệ, không nhận số lớp)
$ctx = [int]$cfg.context_length
$ctxShown = [math]::Ceiling($ctx / 256) * 256     # llama.cpp làm tròn context lên bội số 256: 3011 thành 3072
$gpu = [string]::Format([Globalization.CultureInfo]::InvariantCulture, '{0:0.00}', $cfg.gpu_layers / $cfg.model_layers)
if (Test-Url "http://127.0.0.1:$Port/api/status") {
    Write-Host "Trang web đã chạy sẵn ở cổng $Port." -ForegroundColor Yellow
    if (-not $NoBrowser) { Start-Process "http://127.0.0.1:$Port" }
    exit 0
}

# ---- 2. Máy chủ LM Studio và model
Write-Step 'Bật LM Studio'
$lms = Join-Path $env:USERPROFILE '.lmstudio\bin\lms.exe'
if (-not (Test-Path $lms)) { Stop-Run "Không thấy $lms. Hãy cài LM Studio và mở nó ít nhất một lần." }
if (Test-Url "$baseUrl/models") {
    Write-Host 'Máy chủ LM Studio đã chạy.'
} else {
    & $lms server start --port 1234
    $ok = $false
    for ($i = 0; $i -lt 15 -and -not $ok; $i++) { Start-Sleep -Seconds 2; $ok = Test-Url "$baseUrl/models" }
    if (-not $ok) { Stop-Run "Máy chủ LM Studio không trả lời ở $baseUrl. Hãy mở LM Studio, tab Developer, bấm Start Server." }
    Write-Host 'Đã bật máy chủ LM Studio.'
}

$loaded = @(& $lms ps) | Where-Object { $_ -match "^\s*$([regex]::Escape($model))\s" }
if ($loaded -and ($loaded -join ' ') -match "\s$ctxShown\s") {
    Write-Host "Model $model đã được nạp (context $ctx)."
} else {
    if ($loaded) {
        Write-Host "Model $model đang nạp với thiết lập khác: gỡ ra để nạp lại." -ForegroundColor Yellow
        & $lms unload $model
    }
    $free = Get-FreeGB
    Write-Host "Bộ nhớ trống: $free GB. Model cần khoảng 1,4 GB."
    if ($free -lt 2) {
        Stop-Run 'Không đủ bộ nhớ để nạp model. Hãy đóng bớt ứng dụng (trình duyệt, Zalo, ...) rồi chạy lại.'
    }
    Write-Host "Đang nạp $model (context $ctx, $($cfg.gpu_layers)/$($cfg.model_layers) lớp lên GPU), có thể mất 1 phút..."
    & $lms load $model --context-length $ctx --gpu $gpu --yes
    if ($LASTEXITCODE -ne 0) { Stop-Run "Nạp model $model không thành công. Xem thông báo của LM Studio ở trên." }
}
# ---- 3. Trang web
Write-Step 'Bật trang web'
$env:HF_HOME = Join-Path $PSScriptRoot 'models'
$webArgs = @('-m', 'legalrag.web', '--port', $Port)
$free = Get-FreeGB
if (-not $NoEmbedding -and $free -lt 1.5) {
    Write-Host "Bộ nhớ trống chỉ còn $free GB: chạy chế độ chỉ tìm theo từ khóa (-NoEmbedding)." -ForegroundColor Yellow
    Write-Host 'Muốn tìm đầy đủ thì đóng bớt ứng dụng rồi chạy lại.' -ForegroundColor Yellow
    $NoEmbedding = $true
}
if ($NoEmbedding) { $webArgs += '--no-embedding' }

if (-not $NoBrowser) {
    # Chờ trang sẵn sàng ở nền rồi mở trình duyệt; nạp dữ liệu và mô hình tìm kiếm mất 30 đến 90 giây
    Start-Job -ArgumentList $Port -ScriptBlock {
        param($p)
        for ($i = 0; $i -lt 120; $i++) {
            try { Invoke-WebRequest "http://127.0.0.1:$p/api/status" -UseBasicParsing -TimeoutSec 2 | Out-Null
                  Start-Process "http://127.0.0.1:$p"; return } catch { Start-Sleep -Seconds 2 }
        }
    } | Out-Null
}
Write-Host "Trang sẽ mở ở http://127.0.0.1:$Port khi sẵn sàng. Giữ cửa sổ này mở; Ctrl+C để tắt." -ForegroundColor Green
& $py @webArgs
