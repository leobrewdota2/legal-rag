# Dung lai Action Plan (Word) va WBS (Excel) tu file mau.
#   .\tools\build.ps1            -> chi tao ban nhap trong tools\build
#   .\tools\build.ps1 -Publish   -> ghi de hai file LegalRAG_* o thu muc du an
param([switch]$Publish)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$b = Join-Path $PSScriptRoot 'build'
New-Item -ItemType Directory -Force $b | Out-Null
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) {
    & py -3.12 -m venv (Join-Path $root '.venv')
    & $py -m pip install -q -r (Join-Path $PSScriptRoot 'requirements.txt')
    if ($LASTEXITCODE) { throw 'Cai thu vien that bai' }
}
& $py "$PSScriptRoot\wbs.py" "$root\Project_Work Breakdown Structure.xlsx" "$b\wbs.xlsx"
if ($LASTEXITCODE) { throw 'wbs.py loi' }
& $py "$PSScriptRoot\plan.py" "$root\Project_Action Plan.docx" "$b\plan.docx"
if ($LASTEXITCODE) { throw 'plan.py loi' }

$a = New-Object -ComObject Word.Application
try { $d = $a.Documents.Open("$b\plan.docx", $false, $true); $d.ExportAsFixedFormat("$b\plan.pdf", 17); $d.Close($false) } finally { $a.Quit() }

$a = New-Object -ComObject Excel.Application; $a.DisplayAlerts = $false; $err = 0
try {
    $d = $a.Workbooks.Open("$b\wbs.xlsx"); $a.CalculateFull()
    foreach ($w in $d.Worksheets) { foreach ($c in $w.UsedRange.Cells) { if ($c.Text -match '^#') { $err++; "ERR $($w.Name) $($c.Address()) $($c.Text)" } } }
    $d.Save(); $d.ExportAsFixedFormat(0, "$b\wbs.pdf"); $d.Close($false)
} finally { $a.Quit() }
if ($err) { throw "Excel co $err o loi" }

& $py "$PSScriptRoot\sheet.py" $b plan 4 75
& $py "$PSScriptRoot\sheet.py" $b wbs 1 130
if ($Publish) {
    Copy-Item "$b\plan.docx" "$root\LegalRAG_Action Plan.docx" -Force
    Copy-Item "$b\wbs.xlsx" "$root\LegalRAG_Work Breakdown Structure.xlsx" -Force
    'Da ghi de hai file LegalRAG_*'
} else { "Ban nhap nam trong $b (them -Publish de ghi de file chinh)" }
