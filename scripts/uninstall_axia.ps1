# Desinstalador do Axia + Mako Studio (instalacao por usuario em %LOCALAPPDATA%\Programs\Axia)
param(
    [string]$InstallDir = "",
    [switch]$NoSchedule
)
$ErrorActionPreference = "SilentlyContinue"
if (-not $InstallDir) {
    $here = Split-Path -Parent $MyInvocation.MyCommand.Path
    $InstallDir = (Resolve-Path (Join-Path $here "..\..")).Path
}
$InstallDir = $InstallDir.TrimEnd('\')

# Fecha processos do app rodando a partir desta instalacao
$prefix = ($InstallDir + '\').ToLower()
Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -and ($_.CommandLine.ToLower().Contains($prefix + 'app\mako\app\mako_desktop.ax') -or ($_.ExecutablePath -and $_.ExecutablePath.ToLower().StartsWith($prefix)))
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# Atalhos
$desktop = [Environment]::GetFolderPath("Desktop")
Remove-Item -Force (Join-Path $desktop "Mako Studio.lnk") -ErrorAction SilentlyContinue
$startMenu = Join-Path ([Environment]::GetFolderPath("Programs")) "Axia"
if (Test-Path $startMenu) { Remove-Item -Recurse -Force $startMenu -ErrorAction SilentlyContinue }

# PATH do usuario
$binDir = Join-Path $InstallDir "bin"
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath) {
    $kept = @($userPath -split ";" | Where-Object { $_ -and ($_.TrimEnd('\').ToLower() -ne $binDir.TrimEnd('\').ToLower()) })
    [Environment]::SetEnvironmentVariable("Path", ($kept -join ";"), "User")
}

Write-Host "Axia + Mako Studio removidos de $InstallDir"
if (-not $NoSchedule) {
    Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "timeout /t 2 /nobreak >nul & rmdir /s /q `"$InstallDir`"" -WindowStyle Hidden
}
exit 0
