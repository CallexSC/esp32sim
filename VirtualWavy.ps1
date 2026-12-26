param([string]$Python, [ValidateRange(1,65535)][int]$Port=8790, [switch]$NoBrowser, [string]$StorageRoot)
$ErrorActionPreference = 'Stop'
if (!$Python) {
    $choices = @(Get-ChildItem "$env:LOCALAPPDATA\Python\pythoncore-3.*\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -ExpandProperty FullName)
    $choices += @(Get-Command py.exe, python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source)
    if (!$choices.Count) { throw 'Install Python 3.12+ or supply -Python path\to\python.exe' }
    $Python = $choices[0]
}
$options = @('--port', $Port)
if ($StorageRoot) { $options += @('--root', $StorageRoot) }
if ($NoBrowser) { $options += '--no-browser' }
& $Python -B -u "$PSScriptRoot\tools\wavy-server.py" @options
if ($LASTEXITCODE -and $LASTEXITCODE -ne -1073741510) { throw "Virtual Wavy stopped ($LASTEXITCODE). Check the message above and -Python." }
