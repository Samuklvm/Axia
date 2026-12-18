# Compila os kernels nativos detectando automaticamente gcc / clang / cl.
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
    Write-Output "NO_C_COMPILER: gcc/clang/cl ausentes; use o fallback NumPy Q16.16 (src/q16_ref.py)."
    exit 2
}
if ($kind -eq "gnu") {
    & $cc -O3 -march=native -std=c99 -Wall -Wextra -c "src/kernel_axia_q16.c" -o "build/kernel_axia_q16.o"
    & $cc -O3 -march=native -std=c99 -Wall -Wextra -c "src/kernel_euc_fp32.c" -o "build/kernel_euc_fp32.o"
} else {
    & $cc /O2 /c "src/kernel_axia_q16.c" /Fo"build/kernel_axia_q16.obj"
    & $cc /O2 /c "src/kernel_euc_fp32.c" /Fo"build/kernel_euc_fp32.obj"
}
Write-Output ("COMPILED_WITH=" + $cc)
