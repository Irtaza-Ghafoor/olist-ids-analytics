# Close a Power BI project window, rebuild it, reopen and refresh. Usage: reopen.ps1 <title> <pbip path> [build args]
param([string]$Title, [string]$Pbip, [string]$BuildArgs = "")
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Get-Process PBIDesktop -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like "$Title*" } | Stop-Process -Force
Start-Sleep 4
if ($BuildArgs -ne "skip") { python "$here\build_powerbi.py" $BuildArgs.Split(" ", [StringSplitOptions]::RemoveEmptyEntries) }
Start-Process $Pbip
Start-Sleep 75
& "$here\desk.ps1" focus $Title | Out-Null
Start-Sleep 2
& "$here\desk.ps1" click 1263 264 | Out-Null     # dismiss "relationships modified" banner / refresh
Start-Sleep 8
& "$here\desk.ps1" click 1263 264 | Out-Null     # Refresh now
Start-Sleep 70
