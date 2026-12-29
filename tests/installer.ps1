# Install Hidelark from its Setup file, check what is inside, and remove it again.
param([string]$Setup, [string]$Pictures = "pictures")
$ErrorActionPreference = 'Stop'
$program = Join-Path $env:LOCALAPPDATA 'Programs\Hidelark'
$links = @((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Hidelark Browser.lnk'),
           (Join-Path ([Environment]::GetFolderPath('Programs')) 'Hidelark.lnk'))
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Hidelark'

$run = Start-Process $Setup '/S' -Wait -PassThru
if ($run.ExitCode -ne 0) { throw "Setup ended with $($run.ExitCode)" }
foreach ($path in @("$program\hidelark.exe", "$program\SOURCE.txt", "$program\hidelark-changes.patch",
                    "$program\uBlock-Origin-LICENSE.txt", $key) + $links) {
  if (-not (Test-Path $path)) { throw "Missing after installing: $path" }
}
(Get-Item "$program\hidelark.exe").VersionInfo | Format-List FileDescription, CompanyName, LegalTrademarks, ProductVersion

python own-build/check.py "$program\hidelark.exe" $Pictures
if ($LASTEXITCODE -ne 0) { throw 'The browser did not pass its check' }

# A picture of it opened the way a person would, from the desktop.
Start-Process $links[0]
Start-Sleep 20
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$area = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$image = New-Object System.Drawing.Bitmap $area.Width, $area.Height
[System.Drawing.Graphics]::FromImage($image).CopyFromScreen(0, 0, 0, 0, $image.Size)
$image.Save((Join-Path (Resolve-Path $Pictures) 'desktop.png'))
if (-not (Get-Process hidelark -ErrorAction SilentlyContinue)) { throw 'The shortcut did not open the browser' }

# Installing over a running browser has to stop without breaking it.
$run = Start-Process $Setup '/S' -Wait -PassThru
if ($run.ExitCode -eq 0) { throw 'Setup did not notice that the browser was open' }
if (-not (Test-Path "$program\xul.dll")) { throw 'Setup damaged the open browser' }
Get-Process hidelark | Stop-Process -Force
Start-Sleep 3

$run = Start-Process $Setup '/S' -Wait -PassThru
if ($run.ExitCode -ne 0) { throw "Installing again ended with $($run.ExitCode)" }
Start-Process "$program\uninstall-hidelark.exe" '/S' -Wait
Start-Sleep 10  # the uninstaller carries on from a copy of itself
foreach ($path in @($program, $key) + $links) {
  if (Test-Path $path) { throw "Left behind after removing: $path" }
}
'Installed, checked and removed.'
