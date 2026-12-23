# Instalador do atalho "Mako Studio" (App Desktop 100% Axia .ax)
# Cria atalhos na Area de Trabalho e no Menu Iniciar executando silenciosamente
# `axia run mako/app/mako_desktop.ax` com o icone mako/assets/mako_icon.ico.
#
# Uso:
#   powershell -ExecutionPolicy Bypass -File .\scripts\install_desktop_app.ps1
#   ... -DesktopDir <dir> -StartMenuDir <dir>   (para testes/dry-run)
param(
    [string]$DesktopDir = [Environment]::GetFolderPath("Desktop"),
    [string]$StartMenuDir = (Join-Path ([Environment]::GetFolderPath("Programs")) "Mako Studio"),
    [switch]$NoStartMenu
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$IconPath = Join-Path $RepoRoot "mako\assets\mako_icon.ico"
$Entry = Join-Path $RepoRoot "mako\app\mako_desktop.ax"
if (-not (Test-Path $Entry)) { throw "Entrada .ax nao encontrada: $Entry" }

# Prefere pythonw.exe (sem janela preta de terminal): .venv -> PATH -> python
$Py = Join-Path $RepoRoot ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $Py)) {
    $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if ($cmd) {
        $Py = $cmd.Source
    } else {
        $cmd2 = Get-Command python.exe -ErrorAction SilentlyContinue
        if ($cmd2) { $Py = $cmd2.Source } else { throw "python/pythonw nao encontrado" }
    }
}
if (-not (Test-Path $IconPath)) { $IconPath = Join-Path $RepoRoot "mako\assets\mako_icon.svg" }

$Arguments = '-m axia_lang run "' + $Entry + '" --workdir "' + $RepoRoot + '"'
$Wsh = New-Object -ComObject WScript.Shell

function New-MakoShortcut {
    param([string]$Dir, [string]$Name)
    if (-not (Test-Path $Dir)) { New-Item -ItemType Directory -Path $Dir -Force | Out-Null }
    $lnkPath = Join-Path $Dir ($Name + ".lnk")
    $sc = $Wsh.CreateShortcut($lnkPath)
    $sc.TargetPath = $Py
    $sc.Arguments = $Arguments
    $sc.WorkingDirectory = $RepoRoot
    $sc.IconLocation = ($IconPath + ",0")
    $sc.Description = "Mako Studio - aplicativo desktop 100% Axia (.ax) + Portal-DBSP"
    $sc.WindowStyle = 1
    $sc.Save()
    Write-Output ("Atalho criado: " + $lnkPath)
}

New-MakoShortcut -Dir $DesktopDir -Name "Mako Studio"
if (-not $NoStartMenu) {
    New-MakoShortcut -Dir $StartMenuDir -Name "Mako Studio"
}
Write-Output ("Pronto. Execute o atalho 'Mako Studio' (roda: " + $Py + " " + $Arguments + ").")
