# B-0072 — Falhas de Guarda e Recompilação de Grafos Dinâmicos (torch.compile Guard Misses)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Falhas de Guarda e Recompilação de Grafos Dinâmicos (torch.compile Guard Misses)

### Natureza da afirmação

Compiladores de grafos dinâmicos (ex.: `torch.compile`) especializam o grafo em
função de guardas de forma, tipo e dispositivo. Cada chamada verifica \(G\)
guardas ao custo \(c_g\); quando uma guarda falha, o grafo é recompilado ao
custo \(C_r\). Sem cache de especializações, uma carga que alterna entre \(K\)
assinaturas distintas recompila a cada troca. A barreira é o custo de guarda
mal amortizado: a recompilação domina o tempo total e esconde o trabalho útil.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | chamadas de inferência (cenário: 1200) | \(\mathbb{N}_{\ge1}\) | chamadas |
| \(K\) | assinaturas distintas de forma/tipo (cenário: 6) | \(1 \le K \le N\) | assinaturas |
| \(G\) | guardas verificadas por chamada (cenário: 8) | \(\mathbb{N}_{\ge1}\) | guardas |
| \(c_g\) | custo de uma guarda (cenário: \(15\times10^{-9}\)) | \(\mathbb{R}_{>0}\) | s |
| \(C_r\) | custo de recompilação de um grafo (cenário: \(0{,}025\)) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{base}}\) | tempo sem cache: \(N G c_g + N C_r\) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{Axia}}\) | tempo com cache: \(N G c_g + K C_r\) | \(\mathbb{R}_{>0}\) | s |
| \(S\) | ganho \(T_{\text{base}}/T_{\text{Axia}}\) | \(\mathbb{R}_{\ge1}\) | — |
| \(h\) | taxa de acerto \((N-K)/N\) | \([0,1]\) | — |

### Equações e cenas exatas

\[
T_{\text{base}} = N G c_g + N C_r, \qquad
T_{\text{Axia}} = N G c_g + K C_r, \qquad
S = \frac{N G c_g + N C_r}{N G c_g + K C_r}.
\]

Cena: \(N=1200\), \(K=6\), \(G=8\), \(c_g=15\,\text{ns}\), \(C_r=25\,\text{ms}\).
Guardas totais \(= N G c_g = 0{,}000144\) s. Baseline: \(1200\) compilações,
\(T_{\text{base}} = 30{,}000144\) s. Com cache por assinatura: \(K=6\)
compilações, \(N-K=1194\) acertos (\(h=0{,}995\)), \(T_{\text{Axia}} =
0{,}150144\) s e \(S \approx 199{,}8091\times\).

### Hipóteses

- **H1:** o conjunto de assinaturas observado tem cardinalidade \(K \le N\) e o
  cache indexa por assinatura completa (forma, tipo, dispositivo).
- **H2:** cada chamada paga exatamente \(G c_g\) de guarda, independentemente de
  acerto ou falha; a recompilação só ocorre na primeira vez que uma assinatura
  é vista.
- **H3:** o custo de recompilação \(C_r\) é constante e o grafo especializado
  produz o mesmo resultado que o grafo genérico.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(T_{\text{base}}, T_{\text{Axia}}, S, h\) exatos; Z3: \(N\ge K \Rightarrow T_{\text{Axia}}\le T_{\text{base}}\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via; bits f64 Axia conferem |
| L4 | `verify_adversarial.py` | ≥1.300 casos aleatórios e fronteiras (K=N, K=1) |
| L5 | `verify_axia.py` | `axia/testes/b0072_guard_miss.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: cache de assinaturas, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

O teste `axia/testes/b0072_guard_miss.ax` simula 1200 chamadas com assinatura
cíclica entre 6 formas. O baseline conta uma recompilação a cada troca
(`anterior != s`) e acumula 1200 compilações; o mecanismo mantém uma lista de
cache de assinaturas já compiladas (`cache_tem`) e só adiciona a assinatura na
primeira ocorrência, acumulando 6 compilações e 1194 acertos. O programa
afirma os contadores inteiros, calcula \(T_{\text{base}}\), \(T_{\text{Axia}}\),
\(S\) e \(h\) em f64, imprime a linha `BITS` determinística e termina com
`AXIA-OK`. `src/mecanismo.ax` repete o cache em \(N=24\) chamadas (24 vs 6
compilações, 18 acertos, 4× menos recompilação). Nada de mocks: os laços e a
busca no cache são executados pelo binário nativo compilado pelo Axia.

### Classificação honesta

`VERIFIED_BROKEN`: a recompilação repetida é um custo de engenharia real e é
quebrada de frente pelo cache de grafos especializados por assinatura
(199,8× menos tempo no cenário). A verificação de guardas continua sendo paga
em todas as chamadas; o teto \(T \ge N G c_g\) permanece e é respeitado.
