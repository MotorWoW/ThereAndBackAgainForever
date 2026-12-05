# There and Back Again Forever: installer for Windows 10 / 11. Install.cmd runs this (double-click it).
#
# Puts the app in %LOCALAPPDATA%\tabaf (with a Python of its own there, and the Qt, NumPy, SciPy and
# Pillow packages the map needs), the map in the Start menu, and the There and Back Again Forever
# addon in the game; then builds the map from your OpenMap. Nothing needs administrator rights, and
# nothing outside your user folder and the game's AddOns folder is touched. Run it again to update.
#
# This is the only time a console window is needed: after it, everything is in the map (its Setup tab).
#
#   Install.cmd                  find WoW Forever by itself (the registry, Battle.net's folders, every drive)
#   Install.cmd -Wow "D:\Games\World of Warcraft"
#   Install.cmd -Yes             answer yes to every question

param(
    [string]$Wow = "",
    [switch]$Yes
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"          # (Invoke-WebRequest is far quicker without its bar)

$Here = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $env:LOCALAPPDATA "tabaf"
$App = Join-Path $Data "app"
$Venv = Join-Path $Data "python"
$Py = Join-Path $Venv "Scripts\python.exe"
$PyW = Join-Path $Venv "Scripts\pythonw.exe"
$Menu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\There and Back Again Forever"
$Startup = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
$PythonVersion = "3.12.8"
$Packages = @("PySide6-Essentials", "numpy", "scipy", "pillow")

function Gold($t) { Write-Host $t -ForegroundColor Yellow }
function Dim($t) { Write-Host $t -ForegroundColor DarkGray }
function Fail($t) { Write-Host $t -ForegroundColor Red; exit 1 }
function Ask($q, $default) {
    if ($Yes) { return $true }
    $hint = "[y/N]"
    if ($default) { $hint = "[Y/n]" }
    $a = Read-Host "$q $hint"
    if ($a -eq "") { return $default }
    return $a -match "^[Yy]"
}

Gold "There and Back Again Forever: an explorer's chart for WoW Forever"
Write-Host ""

# ---------------------------------------------------------------- Python (a real one: not the Store's stand-in)
function Find-Python {
    $cands = @()
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        try {
            $p = & $launcher.Source -3 -c "import sys; print(sys.executable)" 2>$null
            if ($p) { $cands += $p.Trim() }
        } catch { }
    }
    foreach ($v in @("313", "312", "311", "310")) {
        $cands += Join-Path $env:LOCALAPPDATA "Programs\Python\Python$v\python.exe"
        $cands += Join-Path $env:ProgramFiles "Python$v\python.exe"
    }
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike "*WindowsApps*") { $cands += $cmd.Source }
    foreach ($c in $cands) {
        if ($c -and (Test-Path $c)) {
            try {
                $ok = & $c -c "import sys; print(1 if sys.version_info >= (3, 10) else 0)" 2>$null
                if ($ok -and $ok.Trim() -eq "1") { return $c }
            } catch { }
        }
    }
    return $null
}

$base = Find-Python
if (-not $base) {
    Gold "Python isn't installed (the map needs Python 3.10 or newer)."
    if (-not (Ask "Install Python $PythonVersion now (from python.org, for you only)?" $true)) {
        Fail "Install Python 3.12 from python.org, then run Install.cmd again."
    }
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($winget) {
        Dim "Installing Python with winget ..."
        & $winget.Source install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
    }
    $base = Find-Python
    if (-not $base) {
        $exe = Join-Path $env:TEMP "python-$PythonVersion-amd64.exe"
        Dim "Downloading Python $PythonVersion from python.org ..."
        Invoke-WebRequest -UseBasicParsing "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-amd64.exe" -OutFile $exe
        Dim "Installing it (for you only) ..."
        Start-Process -Wait -FilePath $exe -ArgumentList "/quiet", "InstallAllUsers=0", "PrependPath=0", "Include_launcher=1", "Include_test=0"
        Remove-Item $exe -ErrorAction SilentlyContinue
        $base = Find-Python
    }
    if (-not $base) { Fail "Python didn't install. Install Python 3.12 from python.org, then run Install.cmd again." }
}
Dim "Python: $base"

# ---------------------------------------------------------------- the map's own Python, with its packages
if (-not (Test-Path $Py)) {
    Gold "Making the map's own Python in $Venv"
    & $base -m venv $Venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $Py)) { Fail "Couldn't make it (python -m venv failed)." }
}
Gold "Getting the packages the map needs (Qt, NumPy, SciPy, Pillow): a few hundred MB the first time ..."
& $Py -m pip install --disable-pip-version-check --upgrade pip | Out-Null
& $Py -m pip install --disable-pip-version-check --upgrade @Packages
if ($LASTEXITCODE -ne 0) { Fail "The packages didn't install (see above). Check your internet connection and run Install.cmd again." }

# ---------------------------------------------------------------- the app (closing the one that's running first)
Gold "Installing to $App"
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like "python*" -and $_.CommandLine -and (($_.CommandLine -like "*$Data*") -or ($_.CommandLine -like "*-m tabaf*")) } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 500
if (Test-Path $App) { Remove-Item -Recurse -Force $App }
Copy-Item -Recurse (Join-Path $Here "app") $App
Get-ChildItem -Recurse -Directory -Filter "__pycache__" $App | Remove-Item -Recurse -Force
Copy-Item (Join-Path $PSScriptRoot "uninstall.ps1") (Join-Path $Data "uninstall.ps1") -Force
# (`tabaf` for anyone who wants it; the map itself never needs it)
Set-Content -Encoding ASCII (Join-Path $Data "tabaf.cmd") "@set `"PYTHONPATH=%~dp0app`"`r`n@`"%~dp0python\Scripts\python.exe`" -m tabaf %*"

# ---------------------------------------------------------------- Start menu, and Settings > Apps (to uninstall)
$shell = New-Object -ComObject WScript.Shell
function Shortcut($path, $arguments, $desc) {
    $s = $shell.CreateShortcut($path)
    $s.TargetPath = $PyW
    $s.Arguments = "`"$App\map.pyw`" $arguments"
    $s.WorkingDirectory = $App
    $s.IconLocation = "$App\icons\tabaf.ico,0"
    $s.Description = $desc
    $s.Save()
}
New-Item -ItemType Directory -Force $Menu | Out-Null
Shortcut (Join-Path $Menu "There and Back Again Forever.lnk") "--show" "The WoW Forever map"
Remove-Item (Join-Path $Menu "There and Back Again Forever (over the game).lnk") -ErrorAction SilentlyContinue   # (1.8's, gone)
$u = $shell.CreateShortcut((Join-Path $Menu "Uninstall There and Back Again Forever.lnk"))
$u.TargetPath = "powershell.exe"
$u.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$Data\uninstall.ps1`""
$u.IconLocation = "$App\icons\tabaf.ico,0"
$u.Save()

$version = (& $Py -c "import sys; sys.path.insert(0, r'$App'); import tabaf; print(tabaf.__version__)").Trim()
$key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ThereAndBackAgainForever"
New-Item -Force $key | Out-Null
Set-ItemProperty $key DisplayName "There and Back Again Forever"
Set-ItemProperty $key DisplayVersion $version
Set-ItemProperty $key Publisher "There and Back Again Forever"
Set-ItemProperty $key DisplayIcon "$App\icons\tabaf.ico"
Set-ItemProperty $key InstallLocation $Data
Set-ItemProperty $key UninstallString "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$Data\uninstall.ps1`""
Set-ItemProperty $key NoModify 1 -Type DWord
Set-ItemProperty $key NoRepair 1 -Type DWord

if (Ask "Start the map (in the tray) when Windows starts, so its key always works?" $false) {
    Shortcut (Join-Path $Startup "There and Back Again Forever.lnk") "--hidden" "The WoW Forever map, in the tray"
} else {
    Remove-Item (Join-Path $Startup "There and Back Again Forever.lnk") -ErrorAction SilentlyContinue
}

# ---------------------------------------------------------------- the game side and the map
Write-Host ""
$env:PYTHONPATH = $App
$setupArgs = @("-m", "tabaf", "setup")
if ($Wow) { $setupArgs += @("--wow", $Wow) }
& $Py @setupArgs
$setupOk = ($LASTEXITCODE -eq 0)

Write-Host ""
if ($setupOk) {
    Gold "Done."
} else {
    Gold "Installed, but setup didn't finish (see above)."
    Write-Host "The map's Setup tab finishes it (and asks for the game's folder if it couldn't find it)."
}
Write-Host ""
Write-Host "  Open the map: There and Back Again Forever, in the Start menu."
Write-Host "  Everything else is in the map, no console needed: its Setup tab rebuilds the map, checks the"
Write-Host "  setup, and sets a key that shows or hides the map from anywhere, the game too."
Write-Host ""
Write-Host "  In game: make sure There and Back Again Forever is ticked in the AddOns list, log in, type /reload."
Write-Host "  Plan a route on the map, press Copy for the game, then in game: /there and Ctrl+V."
Write-Host "  For live position, set WoW's Display Mode to Windowed (Fullscreen)."
Write-Host ""
Start-Process -FilePath $PyW -ArgumentList "`"$App\map.pyw`"", "--show" -WorkingDirectory $App
