# B-0056 — Sobrecarga de Cópia de Buffer em Compositores de Janelas (DWM / Wayland)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Sobrecarga de Cópia de Buffer em Compositores de Janelas (DWM / Wayland)

### Modelo quantitativo

Um compositor copia buffers entre cliente, compositor e scanout. Com resolução
\(W \times H\), bytes por pixel \(b\), \(k\) cópias por quadro, banda de cópia
\(B\) e taxa de atualização \(f\):

\[
S = W H b, \qquad t_{\text{full}} = \frac{k S}{B}, \qquad
r_{\text{full}} = t_{\text{full}} f, \qquad
d_{\max} = \frac{r_{\max}}{r_{\text{full}}}, \qquad
B_{\text{req}} = \frac{k S f}{r_{\max}}.
\]

A política de dano representa o quadro como um conjunto de tiles sujos:
\(d_{\text{eff}} = N_{\text{sujos}}/N_{\text{tiles}}\), reduzindo bytes e tempo
pelo fator \(1/d_{\text{eff}}\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Cenário | Unidade |
|---|---|---|---|
| \(W,H\) | resolução | 3840 × 2160 | px |
| \(b\) | bytes por pixel (RGBA8) | 4 | B/px |
| \(S\) | bytes por buffer de quadro | 33 177 600 | B |
| \(k\) | cópias por quadro (cliente→comp, comp→scanout) | 2 | — |
| \(B\) | banda de cópia | \(10^{10}\) | B/s |
| \(f\) | taxa do quadro | 60 | Hz |
| \(r_{\max}\) | fração máxima do quadro gasta em cópia | \(1/3\) | — |
| \(N_{\text{tiles}}\) | grade 32 × 18 | 576 | tiles |
| \(N_{\text{sujos}}\) | retângulo de dano 8 × 6 | 48 | tiles |

### Hipóteses

- **H1:** a cópia é limitada por banda \(B\) e não se sobrepõe ao render.
- **H2:** o orçamento de cópia é \(r_{\max}=1/3\) do período \(1/f\).
- **H3:** a janela móvel suja exatamente 48 tiles de uma grade de 576.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e unidades |
| L2 | `verify_symbolic.py` | Identidades de \(t_{\text{full}}\), \(d_{\max}\), \(r_{\text{dano}}\) e Z3 sobre o limiar |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 fixados |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios e fronteiras de orçamento |
| L5 | `verify_axia.py` | `axia/testes/b0056_dwm_copy.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A: quadro cheio 6,63552 ms (ratio 0,398) vs dano 0,55296 ms (ratio 0,0332) |
| L7 | `verify_regression.py` | Regressão global e auditoria (camada externa) |

## Mecanismo

`axia/testes/b0056_dwm_copy.ax` marca a grade 32×18 de tiles em uma lista,
conta os 48 tiles sujos com laço real, calcula \(S\), \(t_{\text{full}}\),
\(r_{\text{full}}\), \(d_{\max}\), \(B_{\text{req}}\), \(d_{\text{eff}}\) e
\(t_{\text{dano}}\) com aritmética f64 e fixa os bits das saídas. O quadro cheio
consome 6,63552 ms (39,81% do quadro, acima de 1/3); a composição por dano
consome 0,55296 ms (3,32%), ganho exato de 12× em bytes. `src/mecanismo.ax`
repete a política de tiles sujos, verifica que o orçamento é cumprido e fixa o
ganho de 12×. A representação esparsa por tiles sujos substitui a cópia
monolítica do quadro.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: o custo de cópia deixa de escalar com o quadro ao
representar a saída como dano por tile; o custo explícito é a bookkeeping de
dano e o fallback para quadro cheio quando todo o buffer muda.
