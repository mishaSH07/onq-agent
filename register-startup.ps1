$ErrorActionPreference = 'Stop'
$appRoot = $PSScriptRoot
$shellObject = New-Object -ComObject WScript.Shell
$startupPath = [Environment]::GetFolderPath('Startup')
$shortcut = $shellObject.CreateShortcut((Join-Path $startupPath 'onQ Library Worker.lnk'))
$shortcut.TargetPath = Join-Path $appRoot 'release\win-unpacked\resources\worker\onq-worker.exe'
$shortcut.Arguments = ''
$shortcut.WorkingDirectory = $appRoot
$shortcut.WindowStyle = 7
$shortcut.Description = 'Private onQ Library worker. Starts at Windows sign-in.'
$shortcut.Save()
$desktopPath = [Environment]::GetFolderPath('Desktop')
$dashboard = $shellObject.CreateShortcut((Join-Path $desktopPath 'onQ Library.lnk'))
$dashboard.TargetPath = Join-Path $appRoot 'release\win-unpacked\onQ Library.exe'
$dashboard.Arguments = ''
$dashboard.WorkingDirectory = $appRoot
$dashboard.WindowStyle = 1
$dashboard.Description = 'Open the onQ Library dashboard'
$dashboard.Save()
Write-Output 'Created sign-in startup and desktop dashboard shortcuts.'
