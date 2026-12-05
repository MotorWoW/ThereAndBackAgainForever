# There and Back Again Forever: uninstall on Windows (the Start menu's "Uninstall ...", or Settings >
# Apps). Closes the map, takes out its Start menu entries and its Python, asks before taking the addon
# out of the game and before deleting your map's settings and pins.

$ErrorActionPreference = "Stop"
$Data = Join-Path $env:LOCALAPPDATA "tabaf"
$Conf = Join-Path $env:APPDATA "tabaf"
$Menu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\There and Back Again Forever"
$Startup = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\There and Back Again Forever.lnk"
$Key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ThereAndBackAgainForever"

function Ask($q, $default) {
    $hint = "[y/N]"
    if ($default) { $hint = "[Y/n]" }
    $a = Read-Host "$q $hint"
    if ($a -eq "") { return $default }
    return $a -match "^[Yy]"
}

Write-Host "Uninstalling There and Back Again Forever" -ForegroundColor Yellow
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like "python*" -and $_.CommandLine -and (($_.CommandLine -like "*$Data*") -or ($_.CommandLine -like "*-m tabaf*")) } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 500

# the addon, in the game folder the map was using
$cfgFile = Join-Path $Conf "config.json"
if (Test-Path $cfgFile) {
    try {
        $cfg = Get-Content -Raw $cfgFile | ConvertFrom-Json
        $addon = Join-Path $cfg.flavor "Interface\AddOns\ThereAndBackAgainForever"
        if ($cfg.flavor -and (Test-Path $addon)) {
            if (Ask "Take the There and Back Again Forever addon out of the game too? ($addon)" $true) {
                Remove-Item -Recurse -Force $addon
                Write-Host "  addon removed (its saved data in the game's WTF folder stays, in case you come back)"
            }
        }
    } catch { }
}

Remove-Item -Recurse -Force $Menu -ErrorAction SilentlyContinue
Remove-Item -Force $Startup -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force $Key -ErrorAction SilentlyContinue
foreach ($d in @("app", "python")) {
    Remove-Item -Recurse -Force (Join-Path $Data $d) -ErrorAction SilentlyContinue
}
Remove-Item -Force (Join-Path $Data "tabaf.cmd") -ErrorAction SilentlyContinue
if (Ask "Delete the map's data too (the built map, your settings and pins, $Data)?" $false) {
    Remove-Item -Recurse -Force $Data -ErrorAction SilentlyContinue
    Remove-Item -Recurse -Force $Conf -ErrorAction SilentlyContinue
} else {
    Write-Host "  kept: $Data (installing again picks it up)"
}
Write-Host "Done." -ForegroundColor Yellow
Read-Host "Press Enter to close"
