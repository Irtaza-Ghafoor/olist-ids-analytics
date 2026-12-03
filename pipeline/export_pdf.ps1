# Export the memo, appendix (Word) and deck (PowerPoint) to PDF via Office COM and report page counts.
$out = Join-Path (Split-Path $PSScriptRoot) "deliverables"
$w = New-Object -ComObject Word.Application; $w.Visible = $false
foreach ($n in "1_Decision_Memo_Irtaza_Ahmed", "2_Technical_Appendix_Irtaza_Ahmed") {
  $d = $w.Documents.Open("$out\$n.docx", $false, $true)
  "$n pages: " + $d.ComputeStatistics(2)
  $d.ExportAsFixedFormat("$out\$n.pdf", 17); $d.Close($false)
}
$w.Quit()
Get-Process POWERPNT -ErrorAction SilentlyContinue | Stop-Process -Force
for ($i = 0; $i -lt 6; $i++) { try { $p = New-Object -ComObject PowerPoint.Application; break } catch { Start-Sleep 5 } }
$pr = $p.Presentations.Open("$out\3_Executive_Deck_Irtaza_Ahmed.pptx", $true, $false, $false)
"deck slides: " + $pr.Slides.Count
$pr.SaveAs("$out\3_Executive_Deck_Irtaza_Ahmed.pdf", 32); $pr.Close(); $p.Quit()
