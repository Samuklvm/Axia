# B-0057 — Latência de Despertar de Estados de Economia de Barramento (ASPM / L1 Substates)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Latência de Despertar de Estados de Economia de Barramento (ASPM / L1 Substates)

### Modelo quantitativo

Cada pedido de \(S\) bytes que chega com o link em L1.2 paga a latência de
saída \(L_w\) antes do DMA. Sem agrupamento:

\[
t_{\text{un}} = N\left(L_w + \frac{S}{B}\right), \qquad
t_{\text{bat}} = L_w + \frac{N S}{B}, \qquad
G = \frac{t_{\text{un}}}{t_{\text{bat}}}.
\]

A fração de sobrecarga de um lote de \(n\) pedidos é
\(\phi(n) = \frac{L_w}{L_w + nS/B}\). Exigindo \(\phi(n) \le \alpha\):

\[
n_{\min} = \left\lceil \frac{(1-\alpha) L_w B}{\alpha S} \right\rceil,
\qquad S_{\min} = \frac{1-\alpha}{\alpha}\,L_w B.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Cenário | Unidade |
|---|---|---|---|
| \(L_w\) | latência de saída de L1.2 | 64 | µs |
| \(B\) | banda do link | \(8\times10^9\) | B/s |
| \(S\) | tamanho do pedido | 8192 | B |
| \(N\) | pedidos por lote | 1024 | — |
| \(\alpha\) | fração máxima de sobrecarga | 0,1 | — |
| \(S_{\min}\) | payload mínimo do lote | 4 608 000 | B |
| \(n_{\min}\) | pedidos mínimos | 563 | — |

### Hipóteses

- **H1:** a saída de L1.2 é serializada por despertar; não há sobreposição.
- **H2:** agrupar \(N\) pedidos paga um único \(L_w\) e o mesmo payload total.
- **H3:** a latência de despertar é piso físico de hardware; não é eliminada.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e unidades |
| L2 | `verify_symbolic.py` | Identidades de \(t_{\text{un}}-t_{\text{bat}}=(N-1)L_w\), \(S_{\min}\), \(n_{\min}=563\) via SymPy/Z3 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios e fronteiras de \(n_{\min}\) |
| L5 | `verify_axia.py` | `axia/testes/b0057_aspm_wake.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A: 66,584576 ms/1024 despertares → 1,112576 ms/1 despertar |
| L7 | `verify_regression.py` | Regressão global e auditoria (camada externa) |

## Mecanismo

`axia/testes/b0057_aspm_wake.ax` soma em laço real o custo dos 1024 pedidos
não agrupados e compara com o lote único; calcula a busca inteira do menor lote
que atinge sobrecarga ≤10%, encontrando 563 pedidos (4 612 096 B) e conferindo
que 562 ainda excedem. Fixa os bits f64 de \(t_{\text{un}}\), \(t_{\text{bat}}\),
ganho (~59,85×), sobrecargas, \(S_{\min}\) e o lote mínimo.
`src/mecanismo.ax` agrupa 4096 pedidos em lotes de 640 (6 lotes cheios + 256),
reduzindo 4096 despertares a 7 e mantendo sobrecarga abaixo de 10% por lote.

### Classificação honesta

`VERIFIED_BROKEN`: o agrupamento amortiza a latência de despertar em ~59,85×
(1024 → 1 despertar) e quebra o gargalo de throughput, mas o piso físico de
64 µs por despertar permanece e é explicitamente respeitado; trabalho latência-
sensível de um único pedido ainda paga o piso.
