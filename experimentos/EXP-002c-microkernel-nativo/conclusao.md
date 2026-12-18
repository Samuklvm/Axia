# Conclusão — `EXP-002c`: Micro-Kernel Nativo `int32 Q16.16` (`MUL=0`)

- **Rodada:** `resultados/run_01/`
- **Data de Execução:** 2026-12-18
- **Tempo:** `27.5s`
- **Testes:** `pytest src/test_exp002c.py` — `2/2` aprovados (ausência estática de `*`/`mul` na região `BEGIN_NO_MUL_INFERENCE…END_NO_MUL_INFERENCE` do C; coincidência Q16.16 vs PyTorch `<1e-3`; determinismo bit-a-bit; `CoordFreeze` reduz linhas; zero-delta com `delta_x_zero=True`, `0` passos e `0` linhas de núcleo).
- **Nota de ambiente (honesta):** **não há compilador C disponível** nesta máquina (`gcc`, `clang`, `cl`, `zig`, `rustc`, `go`, `csc` ausentes; `dotnet` sem SDK; sem `numba`/`cython`/`cffi`; `pip` ausente no venv). `build.ps1` confirma `NO_C_COMPILER` (exit 2). Por isso, o benchmark foi executado com o **fallback NumPy Q16.16 exato bit-a-bit** previsto na cláusula da missão; os fontes C, `Makefile` e `build.ps1` ficam prontos para compilação em ambiente com toolchain.

## 1. O que foi entregue

| Arquivo | Função |
| --- | --- |
| `src/kernel_axia_q16.c` | Kernel C `int32_t` Q16.16 (`1.0 = 1<<16`): projeção ternária, `Shift-Sat`, `FWHT-16` (4 estágios + `>>2`), permutação intercalada em passos pares, `Sparse-CSD-Banach` (K=5/7, sem `*`), `g_spec` shift, damping `>>1`, `IsoCSD-16` (≤2 shifts + 1 add/sub), parada Δ e `CoordFreeze`; região auditável `BEGIN_NO_MUL_INFERENCE…END_NO_MUL_INFERENCE` com **0 ocorrências de `*` e 0 tokens `mul`** |
| `src/kernel_euc_fp32.c` | Baseline FP32 denso `32→64→64` (duas camadas, ReLU na primeira), compilável com `-O3 -march=native` |
| `Makefile` / `build.ps1` | Compilação automática detectando `gcc`/`clang`/`cl` (`-O3 -march=native -std=c99` ou `/O2`); `build.ps1` imprime `NO_C_COMPILER` se ausente |
| `src/q16_ref.py` | Emulação NumPy vetorizada **bit-a-bit** do mesmo kernel Q16.16 (`int64` com clip `int32`, apenas add/sub/shift/cmp, zero multiplicações), exportação de parâmetros de um modelo treinado e `pytorch_reference` |
| `src/run_microkernel.py` | Detecção de compilador, validação Q16.16 vs PyTorch, benchmark 100.000 consultas (50 chunks × 2000), adaptive 2048, gráfico, CSV e JSON |
| `src/test_exp002c.py` | 2 testes automatizados (auditoria estática do C + equivalência/CoordFreeze/zero-delta) |

## 2. Equivalência numérica Q16.16 vs PyTorch

Modelo de referência: `Hyp-T3-FWHT-SparseBanach7-Iso16-R8` (`d=32`, `bal_b2_L8`, seed 42, `c=0.25`, `0.6953 KB = 2.838%` de `Euc-FP32 d=64`, `MUL=0`, `g_spec=1`, `iso_idx=0`), 256 consultas de `tree.features`:

| Métrica | Valor | Tolerância | Ok? |
| --- | ---: | ---: | :---: |
| Erro máx. absoluto em `h` (8 passos) | `8.14e-05` | `<1e-3` | ✓ |
| Erro máx. absoluto em `tangent` (`IsoCSD-16` duro) | `2.32e-05` | `<1e-3` | ✓ |
| Determinismo bit-a-bit (2 execuções) | idêntico | exato | ✓ |
| Região C sem `*` / `mul` | `0` / `0` | `0` | ✓ |

O erro `~8e-5` decorre da quantização Q16.16 (passo `1/65536 ≈ 1.5e-5`) acumulada nos 8 passos + shifts `>>`, dentro da tolerância de `1e-3`.

## 3. Benchmark — 100.000 consultas (CPU 1 thread, chunks de 2000)

| Modo | Média (µs/consulta) | p50 (µs) | p95 (µs) | Throughput (q/s) |
| --- | ---: | ---: | ---: | ---: |
| `Euc-FP32 d=64` (PyTorch eager, 1 thread) | **0.197** | 0.188 | 0.294 | 5,07×10⁶ |
| `Axia Q16` fixo R=8 (fallback NumPy) | 15.724 | 15.433 | 18.836 | 6.36×10⁴ |
| `Axia Q16` adaptativo (ε=0.05, η=0.03) | 12.551 | 12.506 | 15.107 | 7.97×10⁴ |
| `Axia Q16` zero-delta (cache-hit puro) | 3.641 | 3.397 | 5.231 | 2.75×10⁵ |

- **Adaptativo (2048 consultas):** `mean_steps = 3.14` (de 8), fração congelada final `0.320`, fração congelada por passo `0.145`, fração de linhas de núcleo economizadas `0.145` (o `CoordFreeze` economiza ~14.5% das linhas e o adaptativo ~61% dos passos; a parada global ε=0.05 já converge cedo).
- **Zero-delta:** 64 consultas pré-computadas em lote; o benchmark mede apenas o caminho de cache-hit (`delta_x_zero=True`, `0` passos, `0` linhas de núcleo, `y` idêntico ao cache).
- **Leitura crítica:** o fallback NumPy é **~63× mais lento** que o `Euc-FP32 d=64` em PyTorch no modo adaptativo (`12.55 µs` vs `0.197 µs`) e **~18× mais lento** no zero-delta (`3.64 µs` vs `0.197 µs`). Isso é esperado: o fallback é uma emulação interpretada em NumPy com dezenas de pequenas operações por passo, enquanto o baseline FP32 roda em C/BLAS otimizado via PyTorch; o benchmark não mede o custo real de um binário C `-O3` (que não pôde ser compilado aqui).

## 4. Critério falsificável (Portão 3) — **NÃO COMPROVADO (sem compilador C; fallback não supera o baseline)**

| Condição | Resultado |
| --- | --- |
| Compilador C detectado | `None` (`compiled=false`) |
| Q16.16 `MUL=0` coincide com PyTorch `<1e-3` | **Sim** (`8.14e-5` em `h`, `2.32e-5` em `tangent`) |
| Auditoria estática do C sem multiplicações | **Sim** (`0` `*`, `0` `mul`) |
| `Axia Q16` (fallback NumPy) mais rápido que `Euc-FP32 d=64` no adaptativo | **Não** (`12.55` vs `0.197 µs`) |
| `Axia Q16` (fallback NumPy) mais rápido que `Euc-FP32 d=64` no zero-delta | **Não** (`3.64` vs `0.197 µs`) |
| **Portão 3 confirmado em metal nativo** | **Não** (`confirmado_metal_nativo=false`) |
| **Portão 3 confirmado via fallback** | **Não** (`confirmado_latencia_fallback=false`) |

**Veredito honesto:** o Portão 3 **não foi comprovado**. A equivalência numérica Q16.16, a auditoria de `MUL=0` e os artefatos de compilação nativa estão prontos e testados; porém, sem toolchain C neste ambiente, não há binário nativo para medir latência real, e o fallback NumPy (exato, mas interpretado) não é competitivo em latência com o baseline FP32 do PyTorch. Em uma máquina com `gcc`/`clang`/`cl`, basta compilar os dois `.c` (`build.ps1` ou `Makefile`) e repetir o benchmark para fechar o portão; os números aqui **não** devem ser citados como prova de velocidade nativa.

## 5. Reprodutibilidade e Arquivos

- **Comando:** `python src/run_microkernel.py` (a partir de `experimentos/EXP-002c-microkernel-nativo/`).
- **JSON oficial:** `resultados/run_01/resultado_exp002c_run_01.json`
- **CSV:** `resultados/run_01/latencia_microkernel.csv`
- **Gráfico:** `resultados/run_01/grafico_01_latencia_microkernel.png`
- **Hipótese:** `hipotese.md`; **testes:** `src/test_exp002c.py` (2/2).
