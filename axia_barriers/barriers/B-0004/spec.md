# B-0004 — Gargalo de Von Neumann (Memory Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Gargalo de Von Neumann (Memory Wall)

### Natureza da afirmação

O modelo de von Neumann compartilha o mesmo caminho de memória para instruções
e dados. Para uma carga de trabalho com intensidade aritmética \(I\) (FLOPs por
byte trafegado), a taxa sustentável é limitada simultaneamente pelo pico de
computação \(F\) e pela banda de memória \(B\):

\[
P = \min(F,\, B\cdot I), \qquad I^* = \frac{F}{B},\qquad
I(K) = \frac{qK}{w}.
\]

Aqui \(q\) é o número de operações por elemento reutilizado e \(w\) o tamanho do
elemento em bytes. A parede de memória é um gargalo de engenharia real: abaixo
de \(I^*\) a banda domina; o mecanismo Axia não cria banda, mas eleva \(I\) por
reuso em registradores (janela rolante / tiling) até o ponto de crista, onde o
limite volta a ser o pico de computação.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(F\) | pico de computação (cenário: \(100\times10^9\)) | \(\mathbb{R}_{>0}\) | FLOP/s |
| \(B\) | banda sustentável de memória (cenário: \(25\times10^9\)) | \(\mathbb{R}_{>0}\) | B/s |
| \(w\) | bytes por elemento (8 para f64) | \(\mathbb{R}_{>0}\) | B |
| \(q\) | operações por elemento usado (2) | \(\mathbb{R}_{>0}\) | FLOP |
| \(K\) | fator de reuso/simultaneidade | \(\mathbb{N}_{\ge1}\) | — |
| \(I(K)=qK/w\) | intensidade aritmética | \(\mathbb{R}_{>0}\) | FLOP/B |
| \(P(K)=\min(F, B I(K))\) | desempenho sustentável | \(\mathbb{R}_{>0}\) | FLOP/s |
| \(L\) | latência de memória (cenário: \(80\times10^{-9}\)) | \(\mathbb{R}_{>0}\) | s |
| \(W\) | tamanho da linha (64) | \(\mathbb{R}_{>0}\) | B |

### Hipóteses

- **H1:** todo elemento carregado da memória é usado \(K\) vezes antes de ser
  descartado (bloco/janela de \(K\) saídas).
- **H2:** abaixo de \(I^*\) a banda \(B\) é saturada; acima, o pico \(F\) limita.
- **H3 (Little):** para saturar \(B\) com latência \(L\) e linha \(W\) são
  necessárias \(N=\lceil B L/W\rceil\) requisições em voo.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | Identidades de \(I(K)\), \(P(K)\), \(K^*=16\), Little \(N=31{,}25\to32\) via SymPy/Z3 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via (racional vs mpmath) |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios e fronteiras tentando violar o teto \(P\le\min(F,BI)\) |
| L5 | `verify_axia.py` | `axia/testes/von_neumann_b4.ax` e `src/mecanismo.ax` reais compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: baseline \(P(1)=6{,}25\) vs mecanismo \(P(16)=100\) GFLOP/s |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, paridade PT/EN, barreiras anteriores |

## Mecanismo

No núcleo Axia, o teste `axia/testes/von_neumann_b4.ax` implementa duas versões
reais de um stencil de largura \(K=16\) sobre uma lista de 64 inteiros: a versão
ingênua relê \(K\) elementos por saída (784 cargas) e a janela rolante lê cada
elemento uma vez (64 cargas), com soma idêntica. Sobre o modelo, calcula e fixa
os bits f64 de \(I(1)=0{,}25\), \(I^*=4\), \(I(16)=4\), \(P(1)=6{,}25\times10^9\),
\(P(16)=10^{11}\), ganho \(16\times\) e \(N=31{,}25\to32\) linhas em voo,
verificando que 31 linhas não saturam \(25\) GB/s e 32 saturam. O mecanismo
`src/mecanismo.ax` repete a janela rolante em 32 elementos e fixa o ganho de
16x no ponto de crista. Nada de mock: ambas as rotinas são compiladas pelo
compilador nativo Axia e executadas com asserções.

### Classificação honesta

`VERIFIED_BROKEN`: o gargalo de banda é quebrado de frente para esta carga por
reuso em registradores (16x medido em contadores exatos), mas o teto físico
\(P\le\min(F,BI)\) permanece e é explicitamente respeitado.
