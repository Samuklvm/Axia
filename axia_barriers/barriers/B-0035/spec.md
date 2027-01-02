# B-0035 — Penhasco de Troca de Especialistas em MoE Out-of-Core (Expert Thrashing)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Penhasco de Troca de Especialistas em MoE Out-of-Core (Expert Thrashing)

### Natureza da afirmação

Em um MoE out-of-core, cada especialista ocupa \(S_e\) bytes no disco e apenas
\(K\) especialistas cabem no cache. Quando o conjunto ativo tem \(W_e=4\)
especialistas e o escalonador percorre um ciclo \(0,1,2,3\) de comprimento \(T\),
a política LRU com \(K<W_e\) falha em todos os acessos porque o ciclo é maior que
a capacidade:

\[
M(K)=
\begin{cases}
T, & 1\le K<W_e,\\
W_e, & K\ge W_e,
\end{cases}
\qquad
B_{\text{disco}}(K)=M(K)\,S_e.
\]

O penhasco ocorre exatamente na fronteira \(K=W_e\): \(M(W_e-1)-M(W_e)=T-W_e\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(W_e\) | especialistas ativos no ciclo | \(4\) | especialistas |
| \(K\) | capacidade do cache de especialistas | \(\mathbb{N}_{\ge1}\) | especialistas |
| \(T\) | número de despachos | \(128=32\cdot4\) | despachos |
| \(S_e\) | tamanho de um especialista | \(67\,108\,864\) (64 MiB) | B |
| \(M(K)\) | faltas de cache (cargas do disco) | \(\mathbb{N}\) | cargas |
| \(B_{\text{disco}}\) | bytes lidos do disco | \(\mathbb{N}\) | B |
| \(\eta(K)\) | taxa de acerto \(1-M(K)/T\) | \([0,1]\) | — |
| \(G\) | ganho \(B_{\text{disco}}(3)/B_{\text{disco}}(4)\) | \(\mathbb{R}_{>0}\) | — |

### Hipóteses

- **H1:** o cache é LRU, a capacidade é um número inteiro de especialistas e cada
  falta carrega o especialista inteiro de \(S_e=64\) MiB.
- **H2:** não há compressão, prefetch parcial nem compartilhamento de pesos entre
  especialistas.
- **H3:** a sequência de despachos é o ciclo \(0,1,2,3\) repetido 32 vezes; todos
  os quatro especialistas são igualmente prováveis nesse ciclo.
- **H4:** o custo de I/O é proporcional aos bytes lidos; o cache não retém dados
  parciais de um especialista evicted.

### Cena exata e camadas de verificação

Para \(K=1,2,3\): \(M(K)=128\), \(\eta=0\), \(B_{\text{disco}}=128\cdot64\) MiB
\(=8\,589\,934\,592\) B (8 GiB). Para \(K=4,5\): \(M=4\), \(\eta=124/128=0{,}96875\),
\(B_{\text{disco}}=4\cdot64\) MiB \(=268\,435\,456\) B (256 MiB). O ganho é
\(8\,589\,934\,592/268\,435\,456=32\times\). O penhasco entre \(K=3\) e \(K=4\)
é de 124 faltas.

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, função \(M(K)\), hipóteses, unidades e cena |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(M(K)\), fronteira \(K=W_e\), bytes e ganho 32× |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo e dupla via; bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 sequências/capacidades aleatórias e fronteira K=3→4 |
| L5 | `verify_axia.py` | `axia/testes/b0035_moe_thrash.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 3 execuções idênticas e bits fixos vs mpmath |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0035_moe_thrash.ax` executa uma simulação LRU real em Axia para
\(K=1,\ldots,5\) sobre a lista de 128 despachos, confirma o penhasco
\(128,128,128,4,4\) e fixa os bits f64 das taxas, bytes e ganho. O mecanismo
`src/mecanismo.ax` aplica escalonamento agrupado por especialista: reordena os
128 despachos preservando a soma e a multiplicidade dos IDs; mesmo com cache
\(K=1\), cada especialista é carregado uma única vez (4 faltas contra 128),
reduzindo 8 GiB para 256 MiB (32×). O custo honesto é o buffer de lote para
reordenar e a latência adicional de esperar o lote fechar.

### Classificação honesta

`VERIFIED_BROKEN`: o penhasco de thrashing em \(K=3\) é quebrado de frente pelo
agrupamento de despachos (4 faltas contra 128, 32× menos bytes), mantendo
explícito que o conjunto ativo de 4 especialistas precisa caber em cache ou ser
processado em lote para não repetir o ciclo.
