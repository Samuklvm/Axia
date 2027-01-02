# B-0061 — Penalidade de Transferência de Texturas via Memória Compartilhada Sem Resizable BAR

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Penalidade de Transferência de Texturas via Memória Compartilhada Sem Resizable BAR

### Modelo quantitativo

Sem Resizable BAR, uma textura de \(S\) bytes é enviada por chunks de \(C\)
bytes através de memória de staging; cada chunk paga um handshake fixo \(L\).
Com banda DMA \(B\):

\[
N(C) = \left\lceil \frac{S}{C} \right\rceil, \qquad
T(C) = \frac{S}{B} + N(C) L, \qquad
\eta(C) = \frac{S/B}{T(C)}, \qquad
\phi(C) = 1 - \eta(C).
\]

O teto de sobrecarga \(\phi(C)\le\alpha\) equivale a
\(N(C) \le \frac{S}{L B}\frac{\alpha}{1-\alpha}\), donde
\(\lfloor \frac{S}{L B}\frac{\alpha}{1-\alpha}\rfloor = 1103\) chunks para
\(\alpha=0,05\). Com ReBAR a textura é mapeada inteira:
\(T_{\text{rebar}} = S/B + L\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Cenário | Unidade |
|---|---|---|---|
| \(S\) | tamanho da textura | 1 073 741 824 (1 GiB) | B |
| \(B\) | banda DMA | \(6{,}4\times10^9\) | B/s |
| \(L\) | handshake por chunk | 8 | µs |
| \(C_{64k}\) | chunk baseline | 65 536 | B |
| \(C_{4M}\) | chunk agrupado | 4 194 304 | B |
| \(\alpha\) | teto de overhead | 0,05 | — |

### Hipóteses

- **H1:** cada chunk exige um handshake serial de 8 µs antes do DMA.
- **H2:** o DMA de todos os chunks soma exatamente \(S/B\), sem sobreposição.
- **H3:** ReBAR paga apenas um handshake e a mesma banda DMA.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e unidades |
| L2 | `verify_symbolic.py` | \(N\), \(T\), \(\eta=1-\phi\), limiar de 1103 chunks e ReBAR via SymPy/Z3 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios e fronteiras de múltiplos de \(C\) |
| L5 | `verify_axia.py` | `axia/testes/b0061_bar_transfer.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A: 64 KiB 298,84 ms (3,59 GB/s) → 4 MiB 169,82 ms (6,32 GB/s) |
| L7 | `verify_regression.py` | Regressão global e auditoria (camada externa) |

## Mecanismo

`axia/testes/b0061_bar_transfer.ax` conta chunks por varredura de offset para
64 KiB (16 384), calcula por divisão inteira 4 MiB (256), 1 MiB (1024) e
512 KiB (2048), e computa \(T(C)\), throughput e eficiência para cada um;
verifica que 1 MiB fica abaixo de 5% de overhead e 512 KiB acima. Busca em laço
o maior número de chunks com overhead ≤5% (1103) e o chunk mínimo
correspondente (~973,5 KB). Confirma eficiência + overhead = 1 e que 4 MiB
atinge 98,8% da banda. `src/mecanismo.ax` percorre o anel de 4 slots de staging
em 256 chunks de 4 MiB, 64 usos por slot, e fixa o ganho de ~1,76× sobre
64 KiB.

### Classificação honesta

`VERIFIED_BROKEN`: lotes de staging de 4 MiB reduzem o overhead de handshake
de 43,9% para 1,2% e recuperam 98,8% da banda DMA disponível; o teto físico
\(S/B\) e o handshake de ReBAR permanecem e são explicitamente contabilizados
(169,82 ms contra 167,78 ms de referência ReBAR).
