# Capture dsh-tm window screenshots for the docs (maintainer tool, Windows only).
#
# Why this exists: the README screenshots go stale every few releases (the one
# shipped until 2026-11-29 still showed v0.1.1 and a settings window without the
# "restore plugins" button). Re-taking them by hand is easy to forget, so this
# script does start -> wait -> capture -> kill in one go.
#
# Usage (from the repo root, in an interactive desktop session):
#   .\scripts\capture-screenshot.ps1 -What main
#   .\scripts\capture-screenshot.ps1 -What settings
#
# Output goes to docs\images\ by default; override with -Out <path>.
param(
    [ValidateSet("main", "settings")]
    [string]$What = "main",
    [string]$Out = ""
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
if (-not $Out) {
    $Out = Join-Path $repo ("docs\images\" + $(if ($What -eq "main") { "main-window.jpg" } else { "settings.jpg" }))
}

Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public class W32 {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
  public delegate bool EnumProc(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h, int x, int y, int cx, int cy, bool repaint);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr p);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  public static List<IntPtr> WindowsOf(uint pid) {
    var list = new List<IntPtr>();
    EnumWindows((h, p) => {
      uint wpid; GetWindowThreadProcessId(h, out wpid);
      if (wpid == pid && IsWindowVisible(h)) list.Add(h);
      return true;
    }, IntPtr.Zero);
    return list;
  }
  public static string Title(IntPtr h) {
    var sb = new StringBuilder(512); GetWindowText(h, sb, 512); return sb.ToString();
  }
}
"@

# 设置按钮在客户区里的位置（主窗口默认尺寸下量出来的；按钮挪了就要重测）
$BTN_X = 724
$BTN_Y = 27

$exe = Join-Path $repo "runtime\python\pythonw.exe"
$arg = Join-Path $repo "dsh_manager.pyw"
if (-not (Test-Path $exe)) { throw "missing $exe (run from the repo or the portable package)" }

$p = Start-Process -FilePath $exe -ArgumentList $arg -PassThru
try {
    $h = [IntPtr]::Zero
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 500
        $p.Refresh()
        if ($p.HasExited) { throw "manager exited early, pid=$($p.Id)" }
        if ($p.MainWindowHandle -ne [IntPtr]::Zero) { $h = $p.MainWindowHandle; break }
    }
    if ($h -eq [IntPtr]::Zero) { throw "no main window after 20s" }

    $saved = New-Object W32+POINT
    [void][W32]::GetCursorPos([ref]$saved)
    [void][W32]::ShowWindow($h, 5)
    [void][W32]::SetForegroundWindow($h)
    Start-Sleep -Milliseconds 2000

    $target = $h
    if ($What -eq "settings") {
        $pt = New-Object W32+POINT
        $pt.X = $BTN_X; $pt.Y = $BTN_Y
        [void][W32]::ClientToScreen($h, [ref]$pt)
        [void][W32]::SetCursorPos($pt.X, $pt.Y)
        Start-Sleep -Milliseconds 200
        [W32]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero)   # LEFTDOWN
        Start-Sleep -Milliseconds 80
        [W32]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)   # LEFTUP
        Start-Sleep -Milliseconds 2500
        foreach ($w in [W32]::WindowsOf([uint32]$p.Id)) {
            if ($w -ne $h -and [W32]::Title($w).Length -gt 0) { $target = $w }
        }
        if ($target -eq $h) { throw "settings window did not open (did the button move?)" }
        # 默认 380px 太窄，「目录」那段会折成四行
        [void][W32]::MoveWindow($target, 140, 60, 520, 820, $true)
        [void][W32]::SetForegroundWindow($target)
        Start-Sleep -Milliseconds 1500
    }

    $c = New-Object W32+RECT
    [void][W32]::GetClientRect($target, [ref]$c)
    $cw = $c.Right - $c.Left
    $ch = $c.Bottom - $c.Top
    $bmp = New-Object System.Drawing.Bitmap $cw, $ch
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $hdc = $g.GetHdc()
    # 1 = PW_CLIENTONLY：只要客户区，不带标题栏、桌面和任务栏
    $ok = [W32]::PrintWindow($target, $hdc, 1)
    $g.ReleaseHdc($hdc)
    $g.Dispose()
    if (-not $ok) { throw "PrintWindow failed" }
    $enc = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq "image/jpeg" }
    $prm = New-Object System.Drawing.Imaging.EncoderParameters 1
    $prm.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality, [long]92)
    $bmp.Save($Out, $enc, $prm)
    $bmp.Dispose()
    [void][W32]::SetCursorPos($saved.X, $saved.Y)
    "saved $Out (${cw}x${ch})"
}
finally {
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
}
