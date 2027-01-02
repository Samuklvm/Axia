# B-0108 — Stall de Sincronização GPU-para-CPU em Queries de Oclusão Dinâmica

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Stall de Sincronização GPU-para-CPU em Queries de Oclusão Dinâmica

### Natureza da afirmação

Um quadro gasta \(G\) milissegundos de trabalho de GPU. Cada consulta de
oclusão lida de forma síncrona força a CPU a esperar a GPU concluir o
trabalho pendente antes de prosseguir, custando \(\ell\) ms de bolha por
consulta. Com \(Q\) consultas síncronas por quadro, o tempo de quadro é

\[
T_{\text{sync}}(Q) = G + Q\,\ell .
\]

O orçamento para 60 fps é \(B = 1000/60 = 50/3 \approx 16{,}667\) ms. O número
máximo de consultas síncronas que cabe no orçamento é
\(Q_{\max} = \lfloor (B-G)/\ell \rfloor\) quando \(G\le B\). O stall total
\(Q\ell\) é tempo em que a CPU espera e a GPU já terminou o quadro: a fração
ociosa é \(Q\ell/T_{\text{sync}}\) e a utilização da GPU é \(G/T_{\text{sync}}\);
as duas somam 1.

O mecanismo é tornar as consultas assíncronas e deferir a leitura do
resultado por um quadro: a CPU consome no quadro \(n\) o resultado das queries
submetidas no quadro \(n-1\), de modo que o tempo de quadro passa a ser
\(T_{\text{async}} = G\), independente de \(Q\), com a mesma informação de
oclusão (defasada de um quadro).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(G\) | trabalho de GPU por quadro (cenário: 9) | \(\mathbb{R}_{>0}\) | ms |
| \(\ell\) | stall por query síncrona (cenário: 1,25) | \(\mathbb{R}_{>0}\) | ms |
| \(Q\) | queries de oclusão por quadro (cenário: 12) | \(\mathbb{N}_{\ge0}\) | queries |
| \(B\) | orçamento 60 fps \(=1000/60=50/3\) | \(\mathbb{R}_{>0}\) | ms |
| \(T_{\text{sync}}\) | tempo de quadro síncrono \(=G+Q\ell\) | \(\mathbb{R}_{>0}\) | ms |
| \(T_{\text{async}}\) | tempo de quadro assíncrono \(=G\) | \(\mathbb{R}_{>0}\) | ms |
| \(Q_{\max}\) | maior \(Q\) síncrono que cabe em \(B\) (cenário: 6) | \(\mathbb{N}_{\ge0}\) | queries |

### Cenas exatas

1. **Baseline \(Q=12\):** \(T_{\text{sync}} = 9 + 12\cdot1{,}25 = 24\) ms;
   \(fps = 1000/24 = 125/3 \approx 41{,}667\); excede \(B\) em
   \(24-50/3 = 22/3 \approx 7{,}333\) ms. Stall total \(=15\) ms; fração ociosa
   \(=15/24=5/8=0{,}625\); utilização da GPU \(=9/24=3/8=0{,}375\).
2. **Fronteira de \(Q\):** \((B-G)/\ell = (23/3)/(5/4) = 92/15 \approx 6{,}133\);
   logo \(Q_{\max}=6\). \(T(6)=9+7{,}5=16{,}5\le B\) e
   \(T(7)=9+8{,}75=17{,}75>B\). Na varredura \(Q=0\ldots12\), 6 valores
   (\(Q=7\ldots12\)) estouram o orçamento e 7 cabem.
3. **Mecanismo assíncrono/deferido:** \(T_{\text{async}} = G = 9\) ms;
   \(fps = 1000/9 \approx 111{,}111\); speedup \(=24/9=8/3\approx 2{,}667\times\);
   utilização da GPU \(=1\); nunca estoura o orçamento (0 violações em
   \(Q=0\ldots64\)).
4. **Limite do modelo:** o assíncrono não elimina \(G\); apenas o stall de
   sincronização \(Q\ell\). Enquanto \(G\le B\) (aqui 9 ms), qualquer \(Q\) cabe.

### Hipóteses

- **H1 (trabalho de GPU constante):** \(G=9\) ms por quadro, independente de
  \(Q\) e do atraso de leitura das queries.
- **H2 (stall aditivo por query):** cada leitura síncrona custa \(\ell=1{,}25\)
  ms de espera da CPU, sem sobreposição entre queries.
- **H3 (deferimento de 1 quadro):** o resultado de oclusão do quadro
  \(n-1\) está disponível no início do quadro \(n\); a decisão de visibilidade
  tolera 1 quadro de latência.
- **H4 (CPU não é o gargalo no modelo assíncrono):** \(T_{\text{async}}=G\)
  até que trabalho de CPU exceda \(G\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(T=G+Q\ell\), derivada \(\ell>0\), 24/9 ms, fps \(125/3\) e \(1000/9\), \(8/3\), \(5/8+3/8=1\), \(Q_{\max}=92/15\), \(T(6),T(7)\); Z3: desigualdades racionais exatas |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 configurações aleatórias: \(T=G+Q\ell\), partição idle+util, \(Q_{\max}\), fronteira 6/7 e varredura \(Q=0\ldots64\) |
| L5 | `verify_axia.py` | `axia/testes/b0108_occlusion_sync.ax` e `src/mecanismo.ax` reais; controle negativo |
| L6 | `benchmark_axia.py` | Tipo A: 24 ms/41,67 fps → 9 ms/111,11 fps em 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, barreiras anteriores |

## Mecanismo

`axia/testes/b0108_occlusion_sync.ax` implementa `t_sync_ms(q, gpu_ms,
stall_ms) = gpu_ms + q*stall_ms` e avalia o cenário \(G=9\), \(\ell=1{,}25\),
\(Q=12\): confirma \(T_{\text{sync}}=24\) ms, \(T_{\text{async}}=9\) ms, fps
\(41{,}667\) e \(111{,}111\), speedup \(8/3\), espera de \(15\) ms, fração
ociosa \(0{,}625\), utilização \(0{,}375\) e excesso \(22/3\) ms. Varre
\(Q=0\ldots12\) contando \(Q_{\max}=6\) e 6 violações síncronas contra 0
assíncronas, e fixa a fronteira exata \(T(6)=16{,}5\) ms \(\le B <
17{,}75=T(7)\). `src/mecanismo.ax` estende a varredura a \(Q=0\ldots64\),
confirmando 58 valores que estouram (de 7 a 64) e nenhum no modelo deferido,
além de comparar utilização \(0{,}375\to1{,}0\) e fixar os bits f64.

### Classificação honesta

`VERIFIED_BROKEN`: o stall de sincronização é quebrado de frente com queries
assíncronas deferidas por 1 quadro — o quadro cai de 24 ms para 9 ms
(\(8/3\times\)), a utilização da GPU sobe de 37,5% para 100% e o limite de 6
queries síncronas deixa de existir. O custo honesto é a latência de 1 quadro
na informação de oclusão e o teto físico \(G=9\) ms, que continua respeitado.
