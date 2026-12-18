# Compila os kernels nativos detectando automaticamente gcc / clang / cl / ziglang (no .venv).
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path "build" | Out-Null

$cc = $null; $kind = $null
foreach ($name in @("gcc", "clang")) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) { $cc = $cmd.Source; $kind = "gnu"; break }
}
if (-not $cc) {
    $cmd = Get-Command "cl" -ErrorAction SilentlyContinue
    if ($cmd) { $cc = $cmd.Source; $kind = "msvc" }
}
if (-not $cc) {
    $repo = Resolve-Path (Join-Path $PSScriptRoot "..\..")
    $py = Join-Path $repo ".venv\Scripts\python.exe"
    if (Test-Path $py) {
        & $py -m ziglang cc --version *> $null
        if ($LASTEXITCODE -eq 0) {
            & $py -m ziglang cc -O3 -march=native -shared -o "build/axia_q16_v4.dll" "src/kernel_axia_q16_v4.c"
            & $py -m ziglang cc -O3 -march=native -S -o "build/kernel_axia_q16_v4.s" "src/kernel_axia_q16_v4.c"
            & $py -m ziglang cc -O3 -march=native -shared -o "build/axia_q16_v3.dll" "src/kernel_axia_q16.c"
            & $py -m ziglang cc -O3 -march=native -S -o "build/kernel_axia_q16_v3.s" "src/kernel_axia_q16.c"
            & $py -m ziglang cc -O3 -march=native -shared -o "build/axia_q16.dll" "src/kernel_axia_q16_v7_legacy.c"
            & $py -m ziglang cc -O3 -march=native -S -o "build/kernel_axia_q16.s" "src/kernel_axia_q16_v7_legacy.c"
            & $py -m ziglang cc -O3 -march=native -shared -o "build/euc_fp32.dll" "src/kernel_euc_fp32.c"
            Write-Output "COMPILED_WITH=ziglang cc (clang/LLVM)"
            exit 0
        }
    }
    Write-Output "NO_C_COMPILER: gcc/clang/cl/ziglang ausentes; use o fallback NumPy Q16.16 (src/q16_ref.py)."
    exit 2
}
if ($kind -eq "gnu") {
    & $cc -O3 -march=native -shared -std=c99 -Wall -Wextra -o "build/axia_q16_v4.dll" "src/kernel_axia_q16_v4.c"
    & $cc -O3 -march=native -shared -std=c99 -Wall -Wextra -o "build/axia_q16_v3.dll" "src/kernel_axia_q16.c"
    & $cc -O3 -march=native -shared -std=c99 -Wall -Wextra -o "build/axia_q16.dll" "src/kernel_axia_q16_v7_legacy.c"
    & $cc -O3 -march=native -shared -std=c99 -Wall -Wextra -o "build/euc_fp32.dll" "src/kernel_euc_fp32.c"
} else {
    & $cc /O2 /LD "src/kernel_axia_q16_v4.c" /Fe"build/axia_q16_v4.dll"
    & $cc /O2 /LD "src/kernel_axia_q16.c" /Fe"build/axia_q16_v3.dll"
    & $cc /O2 /LD "src/kernel_axia_q16_v7_legacy.c" /Fe"build/axia_q16.dll"
    & $cc /O2 /LD "src/kernel_euc_fp32.c" /Fe"build/euc_fp32.dll"
}
Write-Output ("COMPILED_WITH=" + $cc)
