# Captures the primary screen after a 5 second countdown and saves docs/img/jetbrains-<name>.png.
# Usage: powershell -ExecutionPolicy Bypass -File scripts/capture_screen.ps1 <name>
# The countdown gives you time to bring PyCharm (or Air) to the front. Windows PowerShell 5.1, no modules.
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Name
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

# Without DPI awareness Windows scaling makes Screen.Bounds report scaled (smaller) sizes and the capture is cropped.
Add-Type -Namespace Native -Name Dpi -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
[void][Native.Dpi]::SetProcessDPIAware()

$safe = ($Name -replace '[^A-Za-z0-9_-]', '-')
$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root 'docs\img'
if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
$path = Join-Path $dir ("jetbrains-" + $safe + ".png")

for ($i = 5; $i -ge 1; $i--) {
    Write-Host "Capturing in $i..."
    Start-Sleep -Seconds 1
}

$bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$shot = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
$g = [System.Drawing.Graphics]::FromImage($shot)
$g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$g.Dispose()

$maxWidth = 1600
$out = $shot
if ($shot.Width -gt $maxWidth) {
    $h = [int][Math]::Round($shot.Height * $maxWidth / $shot.Width)
    $out = New-Object System.Drawing.Bitmap $maxWidth, $h
    $g2 = [System.Drawing.Graphics]::FromImage($out)
    $g2.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g2.DrawImage($shot, 0, 0, $maxWidth, $h)
    $g2.Dispose()
}

$out.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
if ($out -ne $shot) { $out.Dispose() }
$shot.Dispose()
Write-Host "Saved: $path"
