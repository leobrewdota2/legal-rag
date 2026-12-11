$s="C:\Users\PC\AppData\Local\Temp\claude\s\845978396329\scratchpad"
$py="$s\venv\Scripts\python.exe"
& $py "$s\wbs.py" "$s\tpl.xlsx" "$s\wbs.xlsx"
& $py "$s\plan.py" "$s\tpl.docx" "$s\plan.docx"
$a=New-Object -ComObject Word.Application
try { $d=$a.Documents.Open("$s\plan.docx",$false,$true); $d.ExportAsFixedFormat("$s\plan.pdf",17); $d.Close($false) } finally { $a.Quit() }
$a=New-Object -ComObject Excel.Application; $a.DisplayAlerts=$false
try {
 $d=$a.Workbooks.Open("$s\wbs.xlsx"); $a.CalculateFull()
 foreach($w in $d.Worksheets){ foreach($c in $w.UsedRange.Cells){ if($c.Text -match '^#'){ "ERR $($w.Name) $($c.Address()) $($c.Text)" } } }
 $w=$d.Worksheets.Item(1); foreach($r in 13,14,16,17,75){ "$r " + (('F','G','H','I','K','Y','Z','AD' | % { $w.Range("$_$r").Text }) -join ' | ') }
 $d.Save(); $d.ExportAsFixedFormat(0,"$s\wbs.pdf"); $d.Close($false)
} finally { $a.Quit() }
& $py "$s\sheet.py" $s plan 4 75
& $py "$s\sheet.py" $s wbs 1 130
