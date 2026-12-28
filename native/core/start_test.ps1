# start_test.bat calls this. -Plain: without administrator (then no FPS and no processor temperature). -More: switches for the core.
param([switch]$Plain, [string]$More = "")
$here = $PSScriptRoot
$root = (Resolve-Path "$here\..\..").Path
$data = "$here\data\try"
if (Get-Process Lmonitor -ErrorAction SilentlyContinue) {
    Write-Host "Lmonitor is still open. Right click on its icon beside the clock, choose Exit, then start this file again."
    if (-not $Plain) { Start-Sleep 8; exit 1 }
}
New-Item -ItemType Directory -Force "$data\Lmonitor" | Out-Null
if (-not (Test-Path "$data\Lmonitor\settings.json")) {
    foreach ($f in "settings.json", "sessions.db", "cooling_tests.json", "scans.json", "hardware_layout.json", "netmeter.db", "parts_history.json", "baseline.json") {
        if (Test-Path "$env:APPDATA\Lmonitor\$f") { Copy-Item "$env:APPDATA\Lmonitor\$f" "$data\Lmonitor\$f" }
    }
}
$py = "D:\App\Python312\pythonw.exe"
$window = '\"{0}\" \"{1}\lmonitor\qt\__main__.py\" --window' -f $py, $root
$line = '/data "{0}" /window "{1}" /log "{0}\core.log" {2}' -f $data, $window, $More
if ($Plain) { Start-Process "$here\LmonitorCore.exe" -ArgumentList ($line -replace ' --window"', ' --window --no-admin"') }
else { Start-Process "$here\LmonitorCore.exe" -ArgumentList $line -Verb RunAs }
