# B-0114 — Degradação de Desempenho em RAM Assimétrica (Modo Flex Dual/Single-Channel)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Degradação de Desempenho em RAM Assimétrica (Modo Flex Dual/Single-Channel)

### Natureza da afirmação

No modo Flex, 16 GB são divididos em 8 GB operando em dual-channel
(\(B_f=51{,}2\) GB/s) e 8 GB em single-channel (\(B_s=25{,}6=B_f/2\) GB/s).
Se uma fração \(f\) dos acessos cai na região lenta, a banda efetiva é a média
harmônica:

\[
B_{\mathrm{eff}}(f) = \frac{1}{\frac{1-f}{B_f}+\frac{f}{B_s}}
= \frac{B_f}{1+f},\qquad
\text{degradação} = \frac{B_f}{B_{\mathrm{eff}}} = 1+f.
\]

O interleave ingênuo 50/50 dá \(f=0{,}5\) e \(B_{\mathrm{eff}}=34{,}1333\) GB/s
(degradação 1,5×). A alocação ciente de região enche primeiro os 8 GB rápidos:
para conjunto de trabalho \(W\in[8,16]\) GB, \(f_{\min}=(W-8)/W\). Em \(W=12\)
GB, \(f_{\min}=1/3\) → \(38{,}4\) GB/s (ganho \(1{,}125\times\)); em \(W=10\) GB,
\(f_{\min}=1/5\) → \(42{,}6667\) GB/s (ganho \(1{,}25\times\)); em \(W=16\) GB o
piso \(f=1/2\) permanece. A mudança de paradigma é de representação/alocação:
paginar o conjunto quente na região de banda dupla.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(B_f\) | banda dual-channel (51,2) | \(\mathbb{R}_{>0}\) | GB/s |
| \(B_s=B_f/2\) | banda single-channel (25,6) | \(\mathbb{R}_{>0}\) | GB/s |
| \(C\) | capacidade rápida (8) | \(\mathbb{R}_{>0}\) | GB |
| \(W\) | conjunto de trabalho (10, 12, 16) | \(\mathbb{R}_{>C}\) | GB |
| \(f\) | fração de acessos lentos | \([0,1]\) | — |
| \(B_{\mathrm{eff}}\) | banda efetiva harmônica | \(\mathbb{R}_{>0}\) | GB/s |
| \(f_{\min}\) | fração lenta mínima \((W-C)/W\) | \([0,1)\) | — |
| \(G\) | ganho vs interleave 50/50 | \(\mathbb{R}_{\ge1}\) | — |

### Hipóteses

- **H1:** acessos às duas regiões são serializados pelo controlador; a taxa
  efetiva é a média harmônica ponderada por \(f\).
- **H2:** \(B_s=B_f/2\) e o baseline distribui o conjunto uniformemente entre
  as duas metades (\(f=0{,}5\)) quando \(W\le16\) GB.
- **H3:** o mecanismo aloca os primeiros 8 GB do conjunto na região rápida,
  derramando o excedente \(W-8\) na lenta.
- **H4:** o conjunto é estável durante a fase medida (sem thrashing).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, unidades, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(B_f/(1+f)\), derivada negativa, 38,4; 42,667; ganhos 1,125 e 1,25 |
| L3 | `verify_numeric.py` | mpmath 100 dps + intervalo + dupla via e bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios/fronteira de \(f\), \(W\), \(B_f\), razão |
| L5 | `verify_axia.py` | `axia/testes/b0114_flex_ram.ax` + `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 34,1333→38,4 GB/s (1,125×) e 42,6667 (1,25×) |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0114_flex_ram.ax` conta de fato 120 blocos de 100 MB para
\(W=12\) GB — 80 alocados na região rápida e 40 na lenta — obtendo
\(f=40/120=1/3\), \(B_{\mathrm{eff}}=38{,}4\) GB/s, ganho 1,125×; calcula também
\(W=10\) GB (42,6667 GB/s, ganho 1,25×) e \(W=16\) GB (piso 34,1333 GB/s,
ganho 1,0), com todas as fronteiras verificadas por `afirmar` e bits f64
fixos. `src/mecanismo.ax` percorre os 120 blocos acumulando o peso \(1/B\) de
cada região (\(80/51{,}2+40/25{,}6=3{,}125\)) e obtém \(120/3{,}125=38{,}4\)
GB/s. Ambos são compilados e executados pelo compilador nativo Axia.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a alocação ciente de região muda a representação de
posicionamento (conjunto quente nos 8 GB dual-channel) e supera o interleave
50/50 com ganho exato de 1,125× em \(W=12\) GB e 1,25× em \(W=10\) GB. Piso
honesto: para \(W=16\) GB metade dos acessos é inevitavelmente lenta e a banda
cai para 34,1333 GB/s; a assimetria física permanece.
