# Makes the desktop shortcut on a real Windows machine, opens it twice and checks what runs.
$ErrorActionPreference = 'Stop'
# Developer Edition can hold the provider button, so its file is in use on the second start.
choco install firefox-dev --pre -y --no-progress | Select-Object -Last 3
python browser.py --make-shortcut
if ($LASTEXITCODE) { throw 'No shortcut was made.' }
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Hidelark.lnk'

function Find-Browser {
    # The main process only. Firefox starts its helpers with -contentproc.
    @(Get-CimInstance Win32_Process -Filter "Name='firefox.exe'" |
        Where-Object { $_.CommandLine -like '*PrivacyBrowser*' -and $_.CommandLine -notlike '*contentproc*' })
}

Invoke-Item $link
Start-Sleep 25
$titles = @(Get-Process firefox | Where-Object MainWindowTitle | ForEach-Object MainWindowTitle)
"First window: $($titles -join ' | ')"
$first = Find-Browser
$first | ForEach-Object { "Running: $($_.ProcessId) $($_.CommandLine)" }
if (-not $first) { throw 'The shortcut did not open the browser.' }
$profileFolder = Join-Path $HOME 'PrivacyBrowser\profile'
if (-not (Select-String -Quiet 'network.trr.mode", 3' "$profileFolder\user.js")) { throw 'No private settings.' }
if (-not ($titles -like 'Hidelark*')) { throw 'The start page did not open.' }
if (-not (Select-String -Quiet 'browser.startup.homepage", "moz-extension' "$profileFolder\prefs.js")) { throw 'The start page is not the home page.' }
Get-ChildItem "$profileFolder\extensions" -ErrorAction SilentlyContinue | ForEach-Object { "Button: $($_.Name)" }

Invoke-Item $link
Start-Sleep 15
$second = Find-Browser
$second | ForEach-Object { "Running: $($_.ProcessId) $($_.CommandLine)" }
if (Compare-Object $first.ProcessId $second.ProcessId) { throw 'The second start did not join the first.' }
$stuck = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*browser.py*' })
$stuck | ForEach-Object { "Python: $($_.Name) $($_.CommandLine)" }
$windows = @(Get-Process firefox | Where-Object MainWindowTitle | ForEach-Object MainWindowTitle)
"Window titles: $($windows -join ' | ')"
if ($stuck | Where-Object Name -eq 'python.exe') { throw 'A terminal is open.' }
