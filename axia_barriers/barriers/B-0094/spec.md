# B-0094 — Amplificação de Descompressão em Blocos Grandes sob Leituras Pontuais

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Amplificação de Descompressão em Blocos Grandes sob Leituras Pontuais

### Natureza da afirmação

Formatos colunares e de armazenamento comprimido (Parquet/ORC/blocos) agrupam
dados em blocos grandes. Para ler pontualmente \(r\) bytes de um bloco de \(B\)
bytes comprimidos com taxa \(\rho\), o motor precisa ler \(B/\rho\) bytes do
disco e descomprimir o bloco inteiro \(B\):

\[
A(B,r) = \frac{B}{r}, \qquad
t_{\text{descomp}}(B,D) = \frac{B}{D}, \qquad
G_A = \frac{A(B,r)}{A(b,r)} = \frac{B}{b}.
\]

No cenário \(B=128\) MiB \(=134.217.728\) B, \(r=4096\) B e \(D=500\) MB/s:
\(A=32768\times\) e \(t=268{,}435456\) ms por leitura pontual. Com micro-blocos
\(b=64\) KiB \(=65.536\) B: \(A=16\times\) e \(t=0{,}131072\) ms — ganho de
2048× em amplificação e latência. Um arquivo de \(S=8\) GiB tem 64 blocos
grandes contra 131.072 micro-blocos. A taxa de compressão cai de 5,0× para 4,8×
entre os layouts: 1.717.986.918,4 B → 1.789.569.706,7 B (+71.582.788,3 B =
+4,1667%), custo honesto declarado.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(B\) | tamanho do bloco grande (128 MiB) | \(\mathbb{N}_{>0}\) | B |
| \(b\) | tamanho do micro-bloco (64 KiB) | \(\mathbb{N}_{>0}\) | B |
| \(r\) | leitura pontual (4096) | \(\mathbb{N}_{>0}\) | B |
| \(D\) | throughput de descompressão (500.000.000) | \(\mathbb{R}_{>0}\) | B/s |
| \(S\) | arquivo total (8 GiB = 8.589.934.592) | \(\mathbb{N}_{>0}\) | B |
| \(A(B,r)=B/r\) | amplificação de descompressão | \(\mathbb{R}_{>0}\) | — |
| \(t(B,D)=B/D\) | latência de uma leitura pontual | \(\mathbb{R}_{>0}\) | s |
| \(\rho_g,\rho_m\) | taxas de compressão (5,0 e 4,8) | \(\mathbb{R}_{>0}\) | — |

### Hipóteses

- **H1:** leitura pontual de \(r\le B\) bytes exige descomprimir o bloco inteiro;
  não há índice intra-bloco que permita decodificação parcial.
- **H2:** a descompressão roda a \(D=500\) MB/s e o custo de CPU domina a leitura
  pontual; a amplificação é \(B/r\).
- **H3:** substituir por micro-blocos de \(b=64\) KiB limita a amplificação a
  \(b/r=16\times\), pagando taxa de compressão 4,8× em vez de 5,0×.
- **H4:** o arquivo de 8 GiB é divisível exatamente por ambos os tamanhos de bloco
  (64 e 131.072 blocos).

### Cenas exatas

1. **Bloco grande:** \(A=134.217.728/4096=32768\times\); latência \(268{,}435456\) ms.
2. **Micro-bloco:** \(A=65.536/4096=16\times\); latência \(0{,}131072\) ms.
3. **Ganho:** 2048× em ambas as métricas; 1000 leituras: 128 GiB vs 64 MiB descomprimidos.
4. **Contagem:** 8 GiB / 128 MiB = 64 blocos; 8 GiB / 64 KiB = 131.072 micro-blocos.
5. **Armazenamento:** \(S/5\) vs \(S/4{,}8\); overhead \(S/120=71.582.788{,}27\) B; 4,1667%.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e custo honesto |
| L2 | `verify_symbolic.py` | SymPy: \(A=32768/16\), latências, contagens, overhead \(S/120\), 25/6%; Z3: proporcionalidade e identidades |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.500 casos aleatórios de blocos, leituras, taxas e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0094_block_amp.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 268,44 ms → 0,131 ms (2048×), overhead 4,17%; 3 execuções |
| L7 | `verify_regression.py` | Regressão global e auditoria |

## Mecanismo

`axia/testes/b0094_block_amp.ax` conta por laço os blocos de 8 GiB (`enquanto
n*bloco < total`), obtendo 64 vs 131.072, calcula amplificação, latência e ganho
2048×, simula 1000 leituras pontuais em contadores inteiros (134.217.728.000 B
vs 65.536.000 B, razão inteira 2048) e computa o overhead de compressão 5,0× →
4,8×. `src/mecanismo.ax` repete a contagem e as 100 leituras. O mecanismo é a
subdivisão em micro-blocos de 64 KiB (representação de layout), limitando a
amplificação a 16× com perda de compressão de 4,1667% declarada.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: mudar o layout de blocos de 128 MiB para micro-blocos
de 64 KiB reduz a amplificação de descompressão de 32768× para 16× e a latência
pontual de 268,44 ms para 0,131 ms (2048×), ao custo explícito de +4,1667% em
armazenamento (taxa 5,0× → 4,8×).
