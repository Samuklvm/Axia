# B-0033 — Expulsão de Page Cache do SO por Streaming de Arquivos Maiores que a RAM

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Expulsão de Page Cache do SO por Streaming de Arquivos Maiores que a RAM

### Natureza da afirmação

Ao ler sequencialmente um arquivo maior que a RAM, cada página nova entra no page
cache e empurra para fora páginas quentes reutilizadas por outros processos. O
modelo usa cache LRU de \(C\) quadros, conjunto quente \(\mathcal{H}\) de
\(|\mathcal{H}|=H\le C\) páginas e fluxo frio em blocos de \(B>C\) páginas. Em
cada rodada há \(B\) páginas frias (identificadores \(100+rB+s\)) e depois \(H\)
acessos às páginas quentes \(0,\ldots,H-1\). Para a política LRU:

\[
\text{acertos}=0\ \text{(sem proteção)},\qquad
\text{faltas}_{\text{base}}=R(B+H),
\]

porque o bloco frio \(B>C\) expulsa todo o conjunto quente antes da reutilização.
Com bypass de streaming (`posix_fadvise(POSIX_FADV_DONTNEED)` ou `O_DIRECT`), as
páginas frias não são inseridas no cache; só as \(H\) quentes permanecem:

\[
\text{faltas}_{\text{bypass}}=RB+H,\quad
\text{acertos}_{\text{bypass}}=(R-1)H,\quad
\text{taxa}_{\text{bypass}}=\frac{(R-1)H}{R(B+H)},\quad
\text{taxa}_{\mathcal{H}}=\frac{(R-1)}{R}.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(C\) | capacidade do page cache | \(8\) | páginas |
| \(H\) | páginas quentes protegidas | \(4\) | páginas |
| \(B\) | páginas frias por bloco de streaming | \(16\) (teste), \(32\) (mecanismo) | páginas |
| \(R\) | número de rodadas | \(4\) (teste), \(8\) (mecanismo) | — |
| \(C_{\text{LRU}}\) | estado ordenado do cache | \(C\) posições | páginas |
| \(A\) | total de acessos \(=R(B+H)\) | \(80\) (teste), \(288\) (mecanismo) | acessos |
| \(h\) | acertos totais | \(\mathbb{N}\) | acessos |
| \(h_{\mathcal{H}}\) | acertos no conjunto quente | \(\mathbb{N}\) | acessos |
| \(e_{\mathcal{H}}\) | expulsões de páginas quentes | \(\mathbb{N}\) | páginas |
| \(\tau\) | taxa de acerto | \([0,1]\) | — |

### Hipóteses

- **H1:** o page cache do SO é finito, compartilhado e substituído por LRU.
- **H2:** o fluxo frio é sequencial e maior que o cache; suas páginas não são
  reutilizadas durante a leitura.
- **H3:** o conjunto quente cabe no cache (\(H\le C\)) e é reutilizado a cada rodada.
- **H4:** existe um mecanismo de bypass por arquivo que impede a inserção das
  páginas frias no cache, sem alterar os dados lidos do disco.

### Cena exata e camadas de verificação

No teste, \(C=8,H=4,B=16,R=4\), total de \(80\) acessos. Sem proteção: \(0\) acertos,
\(80\) faltas e \(12\) expulsões de páginas quentes (4 nas rodadas 2, 3 e 4). Com
bypass: faltas \(=4\cdot16+4=68\), acertos \(=3\cdot4=12\), taxa global
\(12/80=0{,}15\), taxa no conjunto quente \(12/16=0{,}75\), expulsões quentes \(=0\)
e cache final com exatamente as 4 páginas quentes. O custo honesto permanece: as
64 páginas frias continuam sendo lidas do disco, uma vez cada.

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo LRU/bypass, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy/Z3: contagens de acertos/faltas, taxas e invariantes de capacidade |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo e dupla via; bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 traços LRU aleatórios comparando proteção e baseline |
| L5 | `verify_axia.py` | `axia/testes/b0033_pagecache_stream.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 3 execuções idênticas, bits vs referência de 100 dígitos |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0033_pagecache_stream.ax` implementa de fato duas simulações LRU
em Axia, com lista ordenada por recência: uma sem proteção e outra com bypass das
páginas frias. Ela afirma os 0/80/12 do baseline, os 12/68/0 do bypass e fixa os
bits f64 das taxas. `src/mecanismo.ax` repete o mecanismo em 8 rodadas de 32
páginas frias: o baseline expulsa 28 páginas quentes e tem 0 acertos; o bypass
tem 28 acertos quentes em 288 acessos, taxa quente de \(28/32=0{,}875\) e nenhuma
expulsão quente.

### Classificação honesta

`VERIFIED_BROKEN`: a expulsão do cache quente pelo streaming é quebrada de
frente pelo bypass explícito do fluxo frio (12 acertos contra 0 no teste; 28
contra 0 no mecanismo), com o custo declarado de que o stream não ganha cache e
paga I/O integral no disco.
