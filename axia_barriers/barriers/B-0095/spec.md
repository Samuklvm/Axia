# B-0095 — Falha de Cache de Dicionários de Compressão Compartilhados

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Falha de Cache de Dicionários de Compressão Compartilhados

### Natureza da afirmação

Compressão com dicionários compartilhados (Zstd/treinados) usa \(K\) dicionários
pequenos (\(d=112\) KiB \(=114.688\) B cada) para comprimir blocos de vários
tenants. Se o cache de dicionários tem capacidade \(C<K\) entradas e os acessos
são uniformes sobre os \(K\) dicionários, a taxa de acerto é \(h=C/K=1/4\). Cada
falha paga recarga do dicionário do armazenamento \(c_l\) mais a descompressão
do bloco \(c_b\):

\[
h = \frac{C}{K}, \qquad
M = N(1-h), \qquad
T_{\text{base}} = N c_b + M c_l,
\]

\[
T_{\text{pin}} = K c_l + N c_b, \qquad
G = \frac{T_{\text{base}}}{T_{\text{pin}}}, \qquad
R_d = \frac{M d}{K d} = \frac{M}{K}.
\]

Com \(N=40.000\) blocos, \(K=32\), \(C=8\), \(c_b=0{,}05\) ms, \(c_l=0{,}2\) ms:
\(M=30.000\) falhas; \(T_{\text{base}}=2.000+6.000=8.000\) ms. Fixando e
agrupando por dicionário (os 32 dicionários ocupam \(32\cdot112\) KiB =
3,5 MiB): \(T_{\text{pin}}=6{,}4+2.000=2.006{,}4\) ms, ganho \(2500/627\approx3{,}9872\times\);
bytes de dicionário lidos caem de 30.000·114.688 = 3.440.640.000 B (3,44 GB)
para 32·114.688 = 3.670.016 B (937,5× menos). O custo honesto é memória do cache
de 896 KiB para 3,5 MiB (+2,625 MiB).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | blocos processados (40.000) | \(\mathbb{N}_{>0}\) | blocos |
| \(K\) | dicionários distintos (32) | \(\mathbb{N}_{>0}\) | dict |
| \(C\) | capacidade do cache LRU (8) | \(0\le C\le K\) | dict |
| \(d\) | tamanho de cada dicionário (114.688) | \(\mathbb{N}_{>0}\) | B |
| \(c_b\) | descompressão por bloco (0,05) | \(\mathbb{R}_{>0}\) | ms |
| \(c_l\) | carga de dicionário (0,2) | \(\mathbb{R}_{>0}\) | ms |
| \(h=C/K\) | taxa de acerto uniforme (0,25) | \([0,1]\) | — |
| \(M=N(1-h)\) | número de falhas (30.000) | \(\mathbb{N}\) | falhas |
| \(T_{\text{base}},T_{\text{pin}}\) | tempos totais | \(\mathbb{R}_{>0}\) | ms |

### Hipóteses

- **H1:** referências aos 32 dicionários são uniformes e independentes; sob LRU
  com capacidade \(C\), a probabilidade de acerto é \(C/K=0{,}25\).
- **H2:** cada bloco processado sempre paga descompressão \(c_b=0{,}05\) ms; cada
  falha de cache paga adicionalmente \(c_l=0{,}2\) ms para recarregar o dicionário.
- **H3:** o mecanismo agrupa os blocos por dicionário e fixa os 32 dicionários
  (3,5 MiB), pagando exatamente 32 cargas e depois 100% de acerto.
- **H4:** a comparação inclui o custo de memória extra (896 KiB → 3,5 MiB); não
  há dicionário gratuito.

### Cenas exatas

1. **Cache \(C=8\) de \(K=32\):** acerto 25%, 10.000 acertos, 30.000 falhas.
2. **Baseline:** \(40.000\cdot0{,}05+30.000\cdot0{,}2=2.000+6.000=8.000\) ms.
3. **Fixado/agrupado:** \(32\cdot0{,}2+40.000\cdot0{,}05=6{,}4+2.000=2.006{,}4\) ms; ganho \(2500/627\).
4. **Bytes de dicionário:** 3.440.640.000 B vs 3.670.016 B = 937,5× menos; memória 896 KiB → 3,5 MiB.
5. **Limite honesto:** se \(M<K\), fixar os \(K\) dicionários custa mais caro que
   o cache pequeno; o ganho só existe quando \(M>K\), como aqui (30.000 ≫ 32).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, hipóteses, limite honesto e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(h=1/4\), \(M=30000\), \(T=8000/2006{,}4\), ganho 2500/627, bytes 937,5×; Z3: orçamento e limites |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.700 casos aleatórios e fronteiras \(C=0,K\), \(M=K\) |
| L5 | `verify_axia.py` | `axia/testes/b0095_dict_cache.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 8.000 ms → 2.006,4 ms (3,987×), 3,44 GB → 3,5 MiB; 3 execuções |
| L7 | `verify_regression.py` | Regressão global e auditoria |

## Mecanismo

`axia/testes/b0095_dict_cache.ax` percorre 40.000 requisições com padrão uniforme
(1 acerto a cada 4), contabiliza 30.000 falhas e 8.000.000 us de custo baseline,
depois simula em laço o escalonamento agrupado por dicionário: 32 cargas de
200 us + 40.000 blocos de 50 us = 2.006.400 us (2.006,4 ms), fixando bits f64 e
bytes de dicionário (3,44 GB → 3.670.016 B). `src/mecanismo.ax` repete a
simulação e confirma ganho ~3,987× e 937,5× menos bytes de dicionário. O
mecanismo é ordenar o processamento por dicionário e fixar o conjunto de
trabalho de 3,5 MiB na memória.

### Classificação honesta

`VERIFIED_BROKEN`: a parede de falhas de cache de dicionários é quebrada de
frente para esta carga por agrupamento por dicionário e fixação do conjunto de
3,5 MiB (8.000 ms → 2.006,4 ms, 3,987×; 937,5× menos bytes de dicionário), com o
custo de +2,625 MiB de memória e o limite \(M<K\) explicitamente respeitados.
