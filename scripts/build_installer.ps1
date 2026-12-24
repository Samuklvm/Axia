# Gera o instalador unico Windows (.exe) do Axia + Mako Studio via IExpress.
# Uso:
#   powershell -ExecutionPolicy Bypass -File .\scripts\build_installer.ps1
#   powershell -ExecutionPolicy Bypass -File .\scripts\build_installer.ps1 -Version 0.3.0-alpha
# Saida padrao: dist\Axia-Mako-Setup-v<Version>.exe (dist/ e ignorado pelo git)
param(
    [string]$Version = "0.7.5",
    [string]$OutFile = "",
    [string]$InstallDir = "",
    [string]$HotDir = "",
    [string]$ColdDir = "",
    [string]$TempDir = "",
    [string]$StorageMode = "split",
    [switch]$SkipPip
)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Dist = Join-Path $Root "dist"
$Cache = Join-Path $Dist "cache"
$Work = Join-Path $Dist "installer_build"
$Payload = Join-Path $Work "payload"
$Stage = Join-Path $Work "stage"
if (-not $OutFile) { $OutFile = Join-Path $Dist ("Axia-Mako-Setup-v" + $Version + ".exe") }
New-Item -ItemType Directory -Force -Path $Dist, $Cache | Out-Null
if (Test-Path $Work) { Remove-Item -Recurse -Force $Work }
New-Item -ItemType Directory -Force -Path $Payload, $Stage, (Join-Path $Payload "python"), (Join-Path $Payload "app"), (Join-Path $Payload "bin") | Out-Null

$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { $Py = (Get-Command python.exe -ErrorAction Stop).Source }

Write-Host "[1/7] Python 3.12.10 embeddable (x64)..."
$EmbedZip = Join-Path $Cache "python-3.12.10-embed-amd64.zip"
if (-not (Test-Path $EmbedZip)) {
    Invoke-WebRequest -UseBasicParsing -Uri "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip" -OutFile $EmbedZip -TimeoutSec 180
}
Expand-Archive -Path $EmbedZip -DestinationPath (Join-Path $Payload "python") -Force
$Pth = Join-Path $Payload "python\python312._pth"
@("python312.zip", ".", "Lib\site-packages", "..\app", "import site") | Set-Content -Path $Pth -Encoding Ascii
$Site = Join-Path $Payload "python\Lib\site-packages"
New-Item -ItemType Directory -Force -Path $Site | Out-Null

if (-not $SkipPip) {
    Write-Host "[2/7] Dependencias no Python embutido (numpy, psutil, requests, blake3, cryptography, pywebview 6.2.1)..."
    & $Py -m pip install --disable-pip-version-check --quiet --upgrade --target $Site --only-binary=:all: "numpy>=1.26.0" "psutil>=7.0.0" "requests>=2.32.0" "blake3>=0.4.0" "cryptography>=42.0.0"
    if ($LASTEXITCODE -ne 0) { throw "pip falhou nas dependencias base" }
    & $Py -m pip install --disable-pip-version-check --quiet --upgrade --target $Site "pywebview==6.2.1"
    if ($LASTEXITCODE -ne 0) { throw "pip falhou no pywebview" }
}

Write-Host "[3/7] Pre-compilando DLLs nativas + manifesto SHA-256 e copiando Axia + Mako Studio..."
& $Py (Join-Path $Root "scripts\build_all_native_dlls.py")
if ($LASTEXITCODE -ne 0) { throw "falha ao pre-compilar DLLs nativas da Axia" }
function Copy-AppDir {
    param([string]$Name, [string[]]$ExcludeDirs)
    $src = Join-Path $Root $Name
    $dst = Join-Path $Payload ("app\" + $Name)
    if (-not (Test-Path $src)) { throw "diretorio ausente: $src" }
    $srcLen = $src.Length + 1
    Get-ChildItem $src -Recurse -File | ForEach-Object {
        $rel = $_.FullName.Substring($srcLen)
        $parts = $rel -split '\\'
        $skip = $false
        foreach ($p in $parts) { if ($ExcludeDirs -contains $p) { $skip = $true } }
        if ($_.Extension -eq ".pyc" -or $_.Extension -eq ".pyo") { $skip = $true }
        if ($skip) { return }
        $target = Join-Path $dst $rel
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
        Copy-Item -Force $_.FullName $target
    }
}
Copy-AppDir -Name "axia_lang" -ExcludeDirs @("__pycache__", "tests")
Copy-AppDir -Name "mako" -ExcludeDirs @("__pycache__", "tests", "build")
Copy-AppDir -Name "mako_lab" -ExcludeDirs @("__pycache__", "tests")
Copy-AppDir -Name "axia_research" -ExcludeDirs @("__pycache__", "tests")
Copy-AppDir -Name "axia_connectors" -ExcludeDirs @("__pycache__", "tests")
Copy-AppDir -Name "axia_engine" -ExcludeDirs @("__pycache__", "tests")
Copy-AppDir -Name "axia_forge" -ExcludeDirs @("__pycache__", "tests")
Copy-AppDir -Name "axia_mesh" -ExcludeDirs @("__pycache__", "tests")
Copy-AppDir -Name "axia_native" -ExcludeDirs @("__pycache__", "tests", "build")
Copy-AppDir -Name "docs" -ExcludeDirs @()
Copy-AppDir -Name "scripts" -ExcludeDirs @("__pycache__")
# Modulos de runtime (.py) de EXP-003 (DBSP/Verbatim/TaintGuard), EXP-005 (parser/corpus) e EXP-002c (cortex Q16)
Copy-AppDir -Name "experimentos\EXP-003-memoria-verbatim-delta\src" -ExcludeDirs @("__pycache__")
Copy-AppDir -Name "experimentos\EXP-005-axia-lm-linguagem-natural\src" -ExcludeDirs @("__pycache__")
Copy-AppDir -Name "experimentos\EXP-002c-microkernel-nativo\src" -ExcludeDirs @("__pycache__")
# Parametros e DLLs AVX2 pre-compiladas do cortex Q16 v6 (o app nao exige ziglang na maquina do usuario)
$exp2c = Join-Path $Root "experimentos\EXP-002c-microkernel-nativo"
$dst2c = Join-Path $Payload "app\experimentos\EXP-002c-microkernel-nativo"
New-Item -ItemType Directory -Force -Path (Join-Path $dst2c "resultados\run_04") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $dst2c "build") | Out-Null
Copy-Item -Force (Join-Path $exp2c "resultados\run_04\model_params_v4.npz") (Join-Path $dst2c "resultados\run_04\model_params_v4.npz")
foreach ($bf in @("axia_q16_v6.dll", "kernel_axia_q16_v6.s", "euc_fp32.dll")) {
    $srcB = Join-Path $exp2c ("build\" + $bf)
    if (-not (Test-Path $srcB)) {
        if ($bf -eq "axia_q16_v6.dll" -or $bf -eq "kernel_axia_q16_v6.s") {
            & $Py (Join-Path $exp2c "src\build_native_v6.py") | Out-Null
        } elseif ($bf -eq "euc_fp32.dll") {
            & $Py (Join-Path $exp2c "src\build_native.py") | Out-Null
        }
    }
    if (Test-Path $srcB) { Copy-Item -Force $srcB (Join-Path $dst2c ("build\" + $bf)) }
    else { throw ("build nativo ausente: " + $srcB) }
}
foreach ($f in @("README.md", "README.en.md", "README.zh-CN.md", "README.ja.md", "pyproject.toml", "requirements.txt")) {
    Copy-Item -Force (Join-Path $Root $f) (Join-Path $Payload ("app\" + $f))
}
Set-Content -Path (Join-Path $Payload "app\INSTALLER_VERSION.txt") -Value ("Axia + Mako Studio v" + $Version) -Encoding Ascii

Write-Host "[4/7] Compilando launchers nativos (axia.exe e mako.exe) com zig cc (x86_64 baseline portatil)..."
$Zig = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Zig)) { $Zig = $Py }
& $Zig -m ziglang cc -target x86_64-windows-gnu -mcpu=x86_64 -fno-sanitize=undefined -O2 -municode -o (Join-Path $Payload "bin\axia.exe") (Join-Path $Root "scripts\installer_launcher_axia.c")
if ($LASTEXITCODE -ne 0) { throw "falha ao compilar axia.exe" }
& $Zig -m ziglang cc -target x86_64-windows-gnu -mcpu=x86_64 -fno-sanitize=undefined -O2 -municode "-Wl,--subsystem,windows" -o (Join-Path $Payload "bin\mako.exe") (Join-Path $Root "scripts\installer_launcher_mako.c")
if ($LASTEXITCODE -ne 0) { throw "falha ao compilar mako.exe" }
Remove-Item -Force (Join-Path $Payload "bin\*.pdb") -ErrorAction SilentlyContinue
# Smoke-test real do launcher compilado (garante zero STATUS_ILLEGAL_INSTRUCTION 0xC000001D)
& (Join-Path $Payload "bin\axia.exe") --help | Out-Null
if ($LASTEXITCODE -ne 0) { throw "smoke-test de bin\axia.exe falhou (exit $LASTEXITCODE)" }

Write-Host "[5/7] Validando Python embutido + axia_lang/mako/conectores antes de empacotar..."
$EmbPy = Join-Path $Payload "python\python.exe"
& $EmbPy -c "import sys, axia_lang, mako, axia_research, axia_connectors, axia_engine, axia_forge, axia_mesh, numpy, psutil, requests, blake3, cryptography, webview; from axia_connectors.secret_vault import SecretVault; print('OK', sys.version.split()[0], 'Axia', axia_lang.__version__, 'Mako', mako.__version__, 'cofre', SecretVault().backend)"
if ($LASTEXITCODE -ne 0) { throw "Python embutido nao importou axia_lang/mako/deps" }

Write-Host "[6/7] Empacotando payload.zip e gerando SFX IExpress..."
Copy-Item -Force (Join-Path $Root "scripts\installer_install.ps1") (Join-Path $Stage "install.ps1")
$InstallArgs = "-InstallDir `"$InstallDir`" -HotDir `"$HotDir`" -ColdDir `"$ColdDir`" -TempDir `"$TempDir`" -StorageMode `"$StorageMode`""
$Bat = @(
    "@echo off",
    "setlocal",
    "cd /d `"%~dp0`"",
    ("powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"%~dp0install.ps1`" " + $InstallArgs + " %*"),
    "set RC=%ERRORLEVEL%",
    "if not `"%AXIA_INSTALL_SILENT%`"==`"1`" pause",
    "exit /b %RC%"
) -join "`r`n"
Set-Content -Path (Join-Path $Stage "install.cmd") -Value $Bat -Encoding Ascii
$ZipOut = Join-Path $Stage "payload.zip"
Compress-Archive -Path (Join-Path $Payload "*") -DestinationPath $ZipOut -CompressionLevel Optimal -Force

# IExpress: usar pasta temporaria sem espacos no caminho (TargetName/SourceFiles0)
$Iex = Join-Path $env:TEMP "opencode\axia_iexpress_build"
if (Test-Path $Iex) { Remove-Item -Recurse -Force $Iex }
New-Item -ItemType Directory -Force -Path $Iex | Out-Null
Copy-Item -Force (Join-Path $Stage "install.cmd"), (Join-Path $Stage "install.ps1"), $ZipOut $Iex
$TargetExe = Join-Path $Iex "Axia-Mako-Setup.exe"
$Sed = @(
    "[Version]",
    "Class=IEXPRESS",
    "SEDVersion=3",
    "[Options]",
    "PackagePurpose=InstallApp",
    "ShowInstallProgramWindow=0",
    "HideExtractAnimation=0",
    "UseLongFileName=1",
    "InsideCompressed=1",
    "CAB_FixedSize=0",
    "CAB_ResvCodeSigning=0",
    "RebootMode=N",
    "InstallPrompt=",
    "DisplayLicense=",
    "FinishMessage=",
    ("TargetName=" + $TargetExe),
    ("FriendlyName=Axia + Mako Studio v" + $Version),
    "AppLaunched=cmd.exe /c install.cmd",
    "PostInstallCmd=<None>",
    "AdminQuietInstCmd=",
    "UserQuietInstCmd=",
    "SourceFiles=SourceFiles",
    "[Strings]",
    "FILE0=`"install.cmd`"",
    "FILE1=`"install.ps1`"",
    "FILE2=`"payload.zip`"",
    "[SourceFiles]",
    ("SourceFiles0=" + $Iex + "\"),
    "[SourceFiles0]",
    "%FILE0%=",
    "%FILE1%=",
    "%FILE2%="
) -join "`r`n"
$SedPath = Join-Path $Iex "installer.sed"
Set-Content -Path $SedPath -Value $Sed -Encoding Ascii
$Iexpress = Join-Path $env:WINDIR "System32\iexpress.exe"
$proc = Start-Process -FilePath $Iexpress -ArgumentList "/N", "/Q", $SedPath -Wait -PassThru -WindowStyle Hidden
if (-not (Test-Path $TargetExe)) { throw "IExpress nao gerou o executavel (rc=$($proc.ExitCode))" }

Write-Host "[7/7] Publicando saida final..."
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutFile) | Out-Null
Copy-Item -Force $TargetExe $OutFile
Copy-Item -Force $ZipOut (Join-Path $Work "payload.zip")
$Info = Get-Item $OutFile
$Hash = (Get-FileHash -Algorithm SHA256 $OutFile).Hash.ToLower()
# Limpa a arvore de staging (milhares de arquivos) mantendo apenas o .exe e o cache do Python embeddable
Remove-Item -Recurse -Force $Work -ErrorAction SilentlyContinue
Write-Host ("OK instalador: " + $OutFile)
Write-Host ("Tamanho: {0:N1} MiB | SHA-256: {1}" -f ($Info.Length / 1MB), $Hash)
