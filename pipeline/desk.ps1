# Desktop helper: screenshot / click / focus window (DPI-aware). Usage:
#   desk.ps1 shot <out.png>      desk.ps1 click <x> <y>      desk.ps1 focus <title-substring>     desk.ps1 keys <sendkeys>
param([string]$Cmd, [string]$A, [string]$B)
Add-Type @"
using System; using System.Runtime.InteropServices;
public class D {
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")] public static extern void mouse_event(int f,int x,int y,int d,int e);
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int c);
}
"@
[void][D]::SetProcessDPIAware()
switch ($Cmd) {
 "shot" {
   Add-Type -AssemblyName System.Windows.Forms, System.Drawing
   $s=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds; $bmp=New-Object System.Drawing.Bitmap $s.Width,$s.Height
   [System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($s.Location,[System.Drawing.Point]::Empty,$s.Size); $bmp.Save($A); $A }
 "click" { [D]::SetCursorPos([int]$A,[int]$B); Start-Sleep -Milliseconds 200; [D]::mouse_event(2,0,0,0,0); [D]::mouse_event(4,0,0,0,0) }
 "focus" {
   $p = Get-Process | Where-Object { $_.MainWindowTitle -like "*$A*" } | Select-Object -First 1
   if ($p) { [D]::ShowWindow($p.MainWindowHandle, 3) | Out-Null; [D]::SetForegroundWindow($p.MainWindowHandle) | Out-Null; "focused $($p.MainWindowTitle)" } else { "not found" } }
 "keys" { Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait($A) }
}
