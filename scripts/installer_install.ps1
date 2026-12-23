# Instalador do pacote Axia + Mako Studio (executado pelo SFX IExpress)
# Instala Python embutido + axia_lang + mako em %LOCALAPPDATA%\Programs\Axia,
# cria atalhos (Mako Studio no Desktop/Menu Iniciar, Axia CLI e Desinstalar)
# e adiciona <installdir>\bin ao PATH do usuario.
param(
    [string]$InstallDir = "",
    [string]$HotDir = "",
    [string]$ColdDir = "",
    [string]$TempDir = "",
    [string]$StorageMode = "",
    [string]$DesktopDir = "",
    [string]$StartMenuDir = "",
    [switch]$NoShortcuts,
    [switch]$NoPath,
    [switch]$KeepExtract,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$ExtraArgs = @()
)

$ErrorActionPreference = "Stop"
# Aceita tambem flags estilo CLI (--install-dir/--hot-dir/--cold-dir/--temp-dir/--storage-mode)
$cliArgs = @($ExtraArgs)
for ($i = 0; $i -lt $cliArgs.Count; $i++) {
    $a = [string]$cliArgs[$i]
    $v = if ($i + 1 -lt $cliArgs.Count) { [string]$cliArgs[$i + 1] } else { "" }
    switch ($a) {
        "--install-dir" { $InstallDir = $v; $i++ }
        "--hot-dir" { $HotDir = $v; $i++ }
        "--cold-dir" { $ColdDir = $v; $i++ }
        "--temp-dir" { $TempDir = $v; $i++ }
        "--storage-mode" { $StorageMode = $v; $i++ }
    }
}
$Version = "0.7.4"
if ($env:AXIA_INSTALL_NO_SHORTCUTS -eq "1") { $NoShortcuts = $true }
if ($env:AXIA_INSTALL_NO_PATH -eq "1") { $NoPath = $true }
if ($env:AXIA_INSTALL_SILENT -eq "1") { $KeepExtract = $false }
if (-not $DesktopDir -and $env:AXIA_DESKTOP_DIR) { $DesktopDir = $env:AXIA_DESKTOP_DIR }
if (-not $StartMenuDir -and $env:AXIA_STARTMENU_DIR) { $StartMenuDir = $env:AXIA_STARTMENU_DIR }
if (-not $InstallDir) {
    if ($env:AXIA_INSTALL_DIR) { $InstallDir = $env:AXIA_INSTALL_DIR }
    else { $InstallDir = Join-Path $env:LOCALAPPDATA "Programs\Axia" }
}
if (-not $HotDir -and $env:AXIA_HOT_DIR) { $HotDir = $env:AXIA_HOT_DIR }
if (-not $ColdDir -and $env:AXIA_COLD_DIR) { $ColdDir = $env:AXIA_COLD_DIR }
if (-not $TempDir -and $env:AXIA_TEMP_DIR) { $TempDir = $env:AXIA_TEMP_DIR }
if (-not $StorageMode -and $env:AXIA_STORAGE_MODE) { $StorageMode = $env:AXIA_STORAGE_MODE }
if (-not $DesktopDir) { $DesktopDir = [Environment]::GetFolderPath("Desktop") }
if (-not $StartMenuDir) { $StartMenuDir = Join-Path ([Environment]::GetFolderPath("Programs")) "Axia" }

$Here = $PSScriptRoot
$PayloadZip = Join-Path $Here "payload.zip"
if (-not (Test-Path $PayloadZip)) { throw "payload.zip nao encontrado em $Here" }

Write-Host ""
Write-Host "============================================================"
Write-Host "  Instalador Axia + Mako Studio v$Version"
Write-Host "============================================================"
Write-Host "Destino: $InstallDir"
Write-Host ""

# Fecha instancias do app rodando a partir do destino antigo (se houver)
try {
    $oldPrefix = ($InstallDir.TrimEnd('\') + '\').ToLower()
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.CommandLine -and ($_.CommandLine.ToLower().Contains($oldPrefix + 'app\mako\app\mako_desktop.ax') -or $_.ExecutablePath -and $_.ExecutablePath.ToLower().StartsWith($oldPrefix))
    } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
} catch { }

$Tmp = Join-Path $Here "extract"
if (Test-Path $Tmp) { Remove-Item -Recurse -Force $Tmp }
Write-Host "[1/4] Extraindo arquivos..."
Expand-Archive -Path $PayloadZip -DestinationPath $Tmp -Force

New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
foreach ($d in @("python", "app", "bin")) {
    $src = Join-Path $Tmp $d
    $dst = Join-Path $InstallDir $d
    if (-not (Test-Path $src)) { throw "payload incompleto: falta $d" }
    if (Test-Path $dst) { Remove-Item -Recurse -Force $dst }
    Copy-Item -Recurse -Force $src $dst
    Write-Host "[2/4] Instalado: $d"
}

# Valida a instalacao (Python embutido + axia_lang + mako + dependencias)
Write-Host "[3/4] Validando Python embutido e pacotes..."
$Py = Join-Path $InstallDir "python\python.exe"
& $Py -c "import axia_lang, mako, axia_connectors, axia_engine, axia_forge, axia_mesh, numpy, psutil, requests, blake3, cryptography, webview; from axia_connectors.secret_vault import SecretVault; print('OK Python', __import__('sys').version.split()[0], '| Axia', axia_lang.__version__, '| Mako', mako.__version__, '| cofre', SecretVault().backend)"
if ($LASTEXITCODE -ne 0) { throw "falha ao validar a instalacao embutida (codigo $LASTEXITCODE)" }
$Entry = Join-Path $InstallDir "app\mako\app\mako_desktop.ax"
if (-not (Test-Path $Entry)) { throw "entrada do Mako Studio ausente: $Entry" }

# v0.6.6 - Seletor livre de instalacao/armazenamento (App/Hot/Cold/Temp, split NVMe+SATA)
# Detecta NVMe/SATA via CIM (storage_layout.detect_windows_drives + suggest_layout) antes dos defaults.
$Mode = if ($StorageMode -and ($StorageMode.ToLower() -in @("split", "single"))) { $StorageMode.ToLower() } else { "split" }
if ((-not $HotDir) -or (-not $ColdDir) -or (-not $TempDir)) {
    try {
        $prevPyPath = $env:PYTHONPATH
        $env:PYTHONPATH = Join-Path $InstallDir "app"
        $sugJs = & $Py -c "import json; from axia_engine import storage_layout as SL; d=SL.detect_windows_drives(); s=SL.suggest_layout(d, storage_mode='$Mode', profile='72gib'); print(json.dumps(s.get('layout') or {}))" 2>$null | Select-Object -Last 1
        $env:PYTHONPATH = $prevPyPath
        if ($sugJs) {
            $sug = $sugJs | ConvertFrom-Json
            if ((-not $HotDir) -and $sug.hot_dir) { $HotDir = [string]$sug.hot_dir }
            if ((-not $ColdDir) -and $sug.cold_dir) { $ColdDir = [string]$sug.cold_dir }
            if ((-not $TempDir) -and $sug.temp_dir) { $TempDir = [string]$sug.temp_dir }
        }
    } catch { Write-Host "[storage] deteccao CIM falhou; usando defaults explicitos" }
}
if (-not $HotDir) { $HotDir = if ($Mode -eq "split") { Join-Path $env:LOCALAPPDATA "Axia\models" } else { Join-Path $InstallDir "models" } }
if (-not $ColdDir) { $ColdDir = if ($Mode -eq "split") { Join-Path $InstallDir "cold" } else { $HotDir } }
if (-not $TempDir) { $TempDir = Join-Path $ColdDir "temp" }
if ($Mode -eq "split" -and $HotDir.Length -ge 2 -and $ColdDir.Length -ge 2 -and ($HotDir.Substring(0,2).ToLower() -eq $ColdDir.Substring(0,2).ToLower())) {
    Write-Warning ("HotDir e ColdDir estao no mesmo volume (" + $HotDir.Substring(0,2) + "); Split NVMe+SATA ideal exige volumes distintos.")
}
foreach ($d in @($InstallDir, $HotDir, $ColdDir, $TempDir)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
$StorageCfg = if ($env:AXIA_STORAGE_CONFIG) { $env:AXIA_STORAGE_CONFIG } else { Join-Path $env:LOCALAPPDATA "Axia\storage_paths.json" }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $StorageCfg) | Out-Null
$StorageObj = [ordered]@{
    app_dir = $InstallDir; hot_dir = $HotDir; cold_dir = $ColdDir; temp_dir = $TempDir
    storage_mode = $Mode; profile = "72gib"
    atualizado_em = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
}
[System.IO.File]::WriteAllText($StorageCfg, ($StorageObj | ConvertTo-Json), (New-Object System.Text.UTF8Encoding($false)))
Write-Host ("[storage] " + $StorageCfg + " | modo=" + $Mode + " | hot=" + $HotDir + " | cold=" + $ColdDir + " | temp=" + $TempDir)

if (-not $NoShortcuts) {
    Write-Host "[4/4] Criando atalhos e registrando PATH..."
    $Wsh = New-Object -ComObject WScript.Shell
    function New-Sc {
        param([string]$LnkPath, [string]$Target, [string]$Args, [string]$WorkDir, [string]$Icon, [string]$Desc)
        $dir = Split-Path -Parent $LnkPath
        if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
        $sc = $Wsh.CreateShortcut($LnkPath)
        $sc.TargetPath = $Target
        if ($Args) { $sc.Arguments = $Args }
        if ($WorkDir) { $sc.WorkingDirectory = $WorkDir }
        if ($Icon) { $sc.IconLocation = ($Icon + ",0") }
        if ($Desc) { $sc.Description = $Desc }
        $sc.WindowStyle = 1
        $sc.Save()
    }
    $MakoExe = Join-Path $InstallDir "bin\mako.exe"
    $AxiaExe = Join-Path $InstallDir "bin\axia.exe"
    $Icon = Join-Path $InstallDir "app\mako\assets\mako_icon.ico"
    $WorkApp = Join-Path $InstallDir "app"
    # Limpa atalhos legados de versoes anteriores se existirem
    $OldName = ("Ar" + "ia Studio.lnk")
    Remove-Item -Force (Join-Path $DesktopDir $OldName) -ErrorAction SilentlyContinue
    Remove-Item -Force (Join-Path $StartMenuDir $OldName) -ErrorAction SilentlyContinue
    New-Sc -LnkPath (Join-Path $DesktopDir "Mako Studio.lnk") -Target $MakoExe -Args "" -WorkDir $WorkApp -Icon $Icon -Desc "Mako Studio - app desktop 100% Axia (.ax)"
    New-Sc -LnkPath (Join-Path $StartMenuDir "Mako Studio.lnk") -Target $MakoExe -Args "" -WorkDir $WorkApp -Icon $Icon -Desc "Mako Studio - app desktop 100% Axia (.ax)"
    New-Sc -LnkPath (Join-Path $StartMenuDir "Axia (CLI).lnk") -Target $AxiaExe -Args "" -WorkDir $env:USERPROFILE -Icon $Icon -Desc "Axia CLI (.ax): axia check | axia run | axia build-portal"
    $Uninst = Join-Path $InstallDir "app\scripts\uninstall_axia.ps1"
    $PsExe = Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe"
    New-Sc -LnkPath (Join-Path $StartMenuDir "Desinstalar Axia.lnk") -Target $PsExe -Args ('-NoProfile -ExecutionPolicy Bypass -File "' + $Uninst + '"') -WorkDir $env:USERPROFILE -Icon $Icon -Desc "Desinstalar Axia + Mako Studio"
    Write-Host "      Atalhos: $DesktopDir\Mako Studio.lnk | $StartMenuDir"

    if (-not $NoPath) {
        $BinDir = Join-Path $InstallDir "bin"
        $UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
        if (-not $UserPath) { $UserPath = "" }
        $parts = @($UserPath -split ";" | Where-Object { $_ -and $_.Trim() -ne "" })
        $already = $false
        foreach ($p in $parts) { if ($p.TrimEnd('\').ToLower() -eq $BinDir.TrimEnd('\').ToLower()) { $already = $true } }
        if (-not $already) {
            $newPath = (($parts + @($BinDir)) -join ";")
            [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
            Write-Host "      PATH do usuario: + $BinDir"
        } else {
            Write-Host "      PATH do usuario: $BinDir ja estava presente"
        }
    }
} else {
    Write-Host "[4/4] Atalhos/PATH ignorados (-NoShortcuts)."
}

if (-not $KeepExtract) {
    Remove-Item -Recurse -Force $Tmp -ErrorAction SilentlyContinue
}

if ($env:AXIA_INSTALL_SILENT -ne "1") {
    try {
        $LaunchBin = Join-Path $InstallDir "bin\mako.exe"
        if (-not (Test-Path $LaunchBin)) { $LaunchBin = Join-Path $InstallDir "bin\mako.exe" }
        Start-Process -FilePath $LaunchBin -WorkingDirectory (Join-Path $InstallDir "app") | Out-Null
        Write-Host "Mako Studio iniciado automaticamente."
    } catch { }
} elseif ($env:AXIA_INSTALL_RELAUNCH -eq "1") {
    try {
        Start-Process -FilePath (Join-Path $InstallDir "bin\mako.exe") -WorkingDirectory (Join-Path $InstallDir "app") | Out-Null
        Write-Host "Mako Studio relancado automaticamente apos a atualizacao."
    } catch { }
}

Write-Host ""
Write-Host "============================================================"
Write-Host "  Axia + Mako Studio v$Version instalados com sucesso!"
Write-Host "  Pasta:   $InstallDir"
Write-Host "  Mako:    $InstallDir\bin\mako.exe  (atalho 'Mako Studio')"
Write-Host "  Axia:    $InstallDir\bin\axia.exe  (nova janela: axia --help)"
Write-Host "  Modelo:  opcional em $InstallDir\app\.cache_models\*.gguf"
Write-Host "============================================================"
Write-Host ""
exit 0
