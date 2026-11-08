$ErrorActionPreference = 'Stop'
$appRoot = $PSScriptRoot
$shellObject = New-Object -ComObject WScript.Shell
$startupPath = [Environment]::GetFolderPath('Startup')
$shortcut = $shellObject.CreateShortcut((Join-Path $startupPath 'onQ Library Worker.lnk'))
$shortcut.TargetPath = Join-Path $appRoot '.venv\Scripts\pythonw.exe'
$shortcut.Arguments = '"' + (Join-Path $appRoot 'launch.py') + '"'
$shortcut.WorkingDirectory = $appRoot
$shortcut.WindowStyle = 7
$shortcut.Description = 'Private onQ Library worker. Starts at Windows sign-in.'
$shortcut.Save()
$desktopPath = [Environment]::GetFolderPath('Desktop')
$dashboard = $shellObject.CreateShortcut((Join-Path $desktopPath 'onQ Library.lnk'))
$dashboard.TargetPath = Join-Path $appRoot '.venv\Scripts\pythonw.exe'
$dashboard.Arguments = '"' + (Join-Path $appRoot 'open_dashboard.py') + '"'
$dashboard.WorkingDirectory = $appRoot
$dashboard.WindowStyle = 7
$dashboard.Description = 'Open the onQ Library dashboard'
$dashboard.Save()
Write-Output 'Created sign-in startup and desktop dashboard shortcuts.'
