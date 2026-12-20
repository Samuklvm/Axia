# EXP-030 — Transição Total para Axia Nativa: *Self-Hosting* DDC `Stage0_C99 -> Stage1 == Stage2`

**Status:** confirmado localmente (`run_01`, Ryzen 5 5600GT, custo US$ 0,00).

## Resultados medidos

| Métrica | Valor |
| --- | ---: |
| `SHA-256(Stage0_Py) == SHA-256(Stage0_C99)` | `True` |
| `SHA-256(Stage1_output)` | `2a9890b90feab7bac5649b890bc5f0daec0eba6b5b0a0784f18cf93b6e5239ea` |
| `SHA-256(Stage2_output)` | `2a9890b90feab7bac5649b890bc5f0daec0eba6b5b0a0784f18cf93b6e5239ea` |
| **Ponto fixo `Stage1 == Stage2` (bit-a-bit)** | **`True`** (`True`) |
| `Stage1.exe == Stage2.exe` (zig `-O2 -s` determinístico) | `True` |
| Bundle do compilador `.ax` | `36984` B · BLAKE3 `e1581fe12fd50149…` |
| Compilação Stage0_Py / Stage0_C99 / Stage1 / Stage2 | `433.2` / `40.63` / `868.12` / `876.8` ms |
| RAM pico de compilação nativa | `20.36` MiB (< 32 MiB) |
| *Cold boot* nativo (mediana / máx.) | `5.29` / `24.09` ms (< 20 ms) |
| Programas `.ax` reais rodando sem `python.exe` | `4/4` |
| `@mul_zero` rejeitado por Stage0_C99 e Stage2 | `True` |
| Aritmética `axia_arith_mul` 0-MUL no assembly | `True` |
| Equivalência bilíngue PT-BR/EN | `True` |
| BLAKE3 canônico (C99 vs Python) | `True` |
| Portões totais | `OK` |

## Programas reais executados sem Python

- `hello.ax`: `Axia Nativo OK 99` (ok=True, sem python.exe=True)
- `fib.ax`: `fib: 0 1 55 610
soma_ate(100): 5050` (ok=True, sem python.exe=True)
- `calc.ax`: `intervalos: 4 4 5 3
aritmetica: 14 24 1 13` (ok=True, sem python.exe=True)
- `strings.ax`: `minusculo: axia-native
sub: axia nativa 
contem: verdadeiro verdadeiro
trocas: 3
blake3: 259e3b3e616c197b08ca8302dec973825fe2168bca0ef3b7c3faf1a7b1a3b62a` (ok=True, sem python.exe=True)

## Leitura

- O compilador semente `stage0_c99/axia_c0.c` implementa lexer/parser bilíngue, checagem estática
  (`@mul_zero`, anotações Gen-6, proveniência/linearidade e `Lente<S,V>`), BLAKE3 ARX 0-MUL e emissão C99.
- O compilador escrito em Axia (`axia_native/compiler/*.ax`) é compilado por duas sementes independentes
  (`Stage0_Py` e `Stage0_C99`) e gera exatamente o mesmo C99; ao compilar a si mesmo produz `Stage2`
  idêntico bit-a-bit (`SHA-256(Stage1_output) == SHA-256(Stage2_output)`).
- O runtime/entrada nativa `axia_native/runtime/axia_native_entry.c` carrega e executa módulos `.ax`
  diretamente via binário compilado; a ponte Python permanece apenas como fallback opcional.

Artefatos: `resultado_exp030_run_01.json`, `resumo_exp030_run_01.csv`, `exp030_selfhost_ddc.png`,
`stage0_py_output.c`, `stage1_output.c`, `stage2_output.c`.
