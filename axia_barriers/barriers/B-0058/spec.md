# B-0058 — Estouro de Buffer de Tiles On-Chip em GPUs Tile-Based (TBDR Spill to DRAM)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Estouro de Buffer de Tiles On-Chip em GPUs Tile-Based (TBDR Spill to DRAM)

### Modelo quantitativo

Em GPU TBDR cada tile de \(T\times T\) pixels tem SRAM de \(C\) bytes. Com
trabalho de \(b\) bytes por pixel, o estouro por tile é
\(\text{ov} = \max(0,\,T^2 b - C)\). O número de tiles do quadro é
\(N_t = \lceil W/T\rceil\lceil H/T\rceil\), o tráfego de spill ida-e-volta é
\(2 N_t\,\text{ov}\) e o tempo a \(B\) bytes/s é \(t_{\text{spill}}\):

\[
b_{\max} = \frac{C}{T^2}, \qquad
t_{\text{spill}} = \frac{2 N_t \max(0, T^2 b - C)}{B}, \qquad
p = \left\lceil \frac{b}{b_{\max}} \right\rceil.
\]

Dividir em \(p\) passes de \(b/p\) bytes/px zera o spill mantendo \(b/p \le b_{\max}\);
o custo explícito é \(p\) vezes o setup de tiles e o resolve final.

### Variáveis, domínios e unidades

| Símbolo | Significado | Cenário | Unidade |
|---|---|---|---|
| \(T\) | lado do tile | 32 | px |
| \(C\) | SRAM on-chip por tile | 131 072 | B |
| \(b\) | working set por pixel | 256 | B/px |
| \(W,H\) | quadro | 1920 × 1080 | px |
| \(N_t\) | tiles por quadro | 2040 | — |
| \(B\) | banda DRAM | \(25\times10^9\) | B/s |
| \(p\) | passes após divisão | 2 | — |

### Hipóteses

- **H1:** todo byte acima de \(C\) por tile transita para DRAM e retorna (2×).
- **H2:** o resolve final de cor RGBA8 grava \(WH\cdot4\) bytes.
- **H3:** cada visita de tile custa 20 ns de setup; o working set é uniforme.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e unidades |
| L2 | `verify_symbolic.py` | \(b_{\max}=128\), overflow, spill, \(t_{\text{spill}}\) e não-estouro com \(p=2\) via SymPy/Z3 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios e fronteiras de capacidade |
| L5 | `verify_axia.py` | `axia/testes/b0058_tbdr_spill.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A: spill 534 773 760 B (21,39 ms) → 2 passes 0 spill (0,413 ms) |
| L7 | `verify_regression.py` | Regressão global e auditoria (camada externa) |

## Mecanismo

`axia/testes/b0058_tbdr_spill.ax` percorre os 2040 tiles somando o estouro
individual e confirma o total de 267 386 880 B por quadro; calcula o tráfego
DRAM ida-e-volta (534 773 760 B) e o tempo de 21,3909504 ms contra o orçamento
de 16,667 ms. Depois calcula o número mínimo de passes (2), verifica que
128 B/px cabe exatamente nos 131 072 B da SRAM e soma o setup de 4080 visitas
(81,6 µs), levando o tempo total a 0,413376 ms. `src/mecanismo.ax` executa a
varredura de 2 passes sobre os 2040 tiles e comprova spill zero.

### Classificação honesta

`VERIFIED_BROKEN`: o estouro de tile é eliminado de frente com divisão em
passes (spill 267 MB → 0, tráfego DRAM 534,77 MB → 8,29 MB), mantendo o teto
físico de \(b_{\max}=128\) B/px por tile e registrando o custo de 2 passes e do
setup extra.
