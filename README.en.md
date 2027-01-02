# Axia Core

Autonomous compiler written in Axia (`.ax`) for Linux and Windows on x64 and ARM64. The compiler, type checker, code generators, ELF64/PE32+ writers and runtime live in `axia/`.

## Honest state after the 2026-01-02 cleanup

- The old 811 "verified barriers" model was batch theatre: 808 template `.ax` tests and 43,004 barrier-folder files were removed.
- Only the 42 core tests in `axia/testes/` remain (including `b0010_ieee754.ax`, `bremermann.ax`, `koomey_b1.ax`) plus `rejeitar/` and `erros/`.
- `Barreiras_Axia_Filtradas.txt` is kept only as a reference catalog of problems. No item is claimed solved without a real implementation in the Axia core and a report under `milestones/`.
- No performance, coverage or verification number is published without a reproducible artifact and a real `git diff` in the Axia core.

## Build and test

```powershell
# Windows x64 (seed binary already in axia/bin)
axia\bin\windows-x64\axia.exe build axia\axia.ax -o axia2.exe
axia2.exe build axia\axia.ax -o axia3.exe
# axia2.exe and axia3.exe must be bit-for-bit identical to the seed binary

# One core test
axia2.exe build axia\testes\nucleo.ax -o nucleo.exe
.\nucleo.exe
```

The full self-build and core test flow is in `.github/workflows/axia-core.yml`. Compiler details: [`axia/README.md`](axia/README.md). Repository rules: [`AGENTS.md`](AGENTS.md) and [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md).

## M-01 — Real local-inference core

Next engineering stage, in strict order:

1. **M-01A** — aligned zero-GC arena, aligned block I/O, multi-file streaming with fixed buffers and bounded-RSS proof.
2. **M-01B** — native grouped Q4/Q2 packing with super-weight protection and real binary cartridges.
3. **M-01C** — fused dequantizing GEMV over Q4/Q2 without materializing the matrix, verified against NumPy FP64 and 100-digit `mpmath`.
4. **M-01D** — out-of-core MoE scheduler with bounded LRU/LFU cache, prefetch and real I/O measurements.

Each sub-milestone only advances after it compiles in the core, passes every test, and is committed with a factual report at `milestones/M-01X/REPORT.md`.
