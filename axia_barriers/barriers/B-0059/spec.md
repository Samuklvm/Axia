# B-0059 — Penhasco de Overdraw de Transparências em iGPUs e GPUs Móveis

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Penhasco de Overdraw de Transparências em iGPUs e GPUs Móveis

### Modelo quantitativo

Para \(P\) pixels, \(L\) camadas translúcidas, taxa de fragmentos \(R\),
bytes de blend por camada \(b\) e banda \(B_m\):

\[
t_{\text{frag}}(L) = \frac{PL}{R}, \qquad
t_{\text{mem}}(L) = \frac{PLb}{B_m}, \qquad
t_{\text{total}}(L) = t_{\text{op}} + \max\!\left(t_{\text{frag}}, t_{\text{mem}}\right).
\]

O penhasco ocorre quando \(t_{\text{total}}(L)\) cruza o período \(1/f\).
Com ordenação frente-para-tras e transparência \(\alpha\), a fração de
fragmentos ainda visível na camada \(i\) é \((1-\alpha)^i\), logo as camadas
efetivas sombreadas são

\[
L_{\text{eff}} = \sum_{i=0}^{L-1}(1-\alpha)^i = \frac{1-(1-\alpha)^L}{\alpha}.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Cenário | Unidade |
|---|---|---|---|
| \(P\) | pixels | 2 073 600 | px |
| \(L\) | camadas transparentes | 8 | — |
| \(R\) | taxa de fragmentos | \(1{,}2\times10^9\) | px/s |
| \(B_m\) | banda de memória | \(12{,}8\times10^9\) | B/s |
| \(b\) | leitura+escrita de blend RGBA8 | 8 | B/px |
| \(t_{\text{op}}\) | cena opaca | 0,004 | s |
| \(\alpha\) | opacidade por camada | 0,5 | — |
| \(f\) | taxa alvo | 60 | Hz |

### Hipóteses

- **H1:** fragmento e memória se sobrepõem, valendo o máximo dos dois tempos.
- **H2:** a ordem frente-para-tras faz o fragmento contribuir só com a
  transmissividade restante; a série é exatamente geométrica.
- **H3:** o custo de blend é 8 B por pixel por camada.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e unidades |
| L2 | `verify_symbolic.py` | \(t(7)\le1/60<t(8)\), \(L_{\max}\), série fechada \(255/128\), Z3 em \(L\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios de \(\alpha\), \(P\), \(L\), \(R\), \(B_m\) |
| L5 | `verify_axia.py` | `axia/testes/b0059_overdraw_cliff.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A: L=8 17,824 ms (56,1 fps) → early-Z 7,4425 ms (4,016× menos camadas) |
| L7 | `verify_regression.py` | Regressão global e auditoria (camada externa) |

## Mecanismo

`axia/testes/b0059_overdraw_cliff.ax` calcula os tempos de fragmento e
memória para 1080p, confirma que \(L=7\) cabe (16,096 ms) e \(L=8\) estoura
(17,824 ms, 56,1 fps), acha por busca em laço \(L_{\max}=7\) e acumula em laço
a transmissividade de 8 camadas com \(\alpha=0,5\), obtendo 255/128 =
1,9921875 camadas efetivas e transmissividade final 1/256. Confere a série
fechada e obtém \(t_{\text{eff}}=7,4425\) ms com redução de 4,0157×.
`src/mecanismo.ax` executa a ordenação frente-para-tras com limiar de rejeição
1/1024 e fixa os mesmos valores.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: reordenar camadas frente-para-tras com rejeição
antecipada muda a representação da composição (transmissividade acumulada em
vez de somar todas as camadas) e devolve a margem de 60 Hz; o custo explícito
é a ordenação das camadas e o limite de preenchimento continua valendo para as
camadas que permanecem visíveis (a série para em \(1/\alpha\) camadas
efetivas).
