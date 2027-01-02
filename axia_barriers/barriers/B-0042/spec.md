# B-0042 — Thrashing de Cache L1D por Tabelas de Busca (LUT Footprint Ceiling)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Thrashing de Cache L1D por Tabelas de Busca (LUT Footprint Ceiling)

### Natureza da afirmação

Uma LUT de 16 bits de índice com entradas f64 ocupa

\[
F_{\text{base}} = 65536 \times 8 = 524288\ \text{B} = 512\ \text{KiB},
\]

enquanto a cache L1D modelada tem \(C = 32\ \text{KiB} = 32768\ \text{B}\),
linha de 64 B, 64 conjuntos e 8 vias (512 linhas). A tabela é \(F_{\text{base}}/C = 16\)
vezes maior que a cache; acessos pseudoaleatórios têm taxa de falta de 100% no
modelo LRU. Se a tabela tem posto aditivo,

\[
T[i] = A\left(\left\lfloor i/256 \right\rfloor\right) +
       B(i \bmod 256), \quad
A[h] = 3h - 384,\quad B[l] = 2l - 255,
\]

então duas tabelas de \(256\) entradas f64 (2 KiB cada, 64 linhas no total)
substituem a tabela de 512 KiB dentro da L1D, ao custo honesto de duas leituras
por consulta:

\[
\text{lat}_{\text{base}} = 1 + 1\cdot 11 = 12,\qquad
\text{lat}_{\text{fac}} = 2\left(1 + \frac{64}{2048}\cdot 11\right) = \frac{43}{16},
\qquad S = \frac{12}{43/16} = \frac{192}{43} \approx 4{,}465.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(C\) | capacidade L1D | \(32768\) | B |
| \(L_{\text{linha}}\) | linha de cache | \(64\) | B |
| \(F_{\text{base}}\) | pegada da LUT completa | \(524288\) | B |
| \(F_{\text{fac}}\) | pegada das duas tabelas fatoradas | \(4096\) | B |
| \(N\) | consultas | \(1024\) | consulta |
| \(M_{\text{base}}\) | faltas baseline | \(1024\) | falta |
| \(M_{\text{fac}}\) | faltas fatoradas | \(64\) | falta |
| \(\rho_{\text{base}}\) | taxa de falta baseline | \(1\) | — |
| \(\rho_{\text{fac}}\) | taxa de falta fatorada | \(64/2048 = 1/32\) | — |
| \(S\) | ganho de latência efetiva | \(192/43\) | — |

### Hipóteses

- **H1:** cache L1D de 32 KiB, 64 B/linha, 64 conjuntos, 8 vias, substituição LRU.
- **H2:** cada acesso à tabela completa gera 1 leitura; a forma fatorada gera 2 leituras.
- **H3:** acerto custa 1 ciclo e falta adiciona 11 ciclos (latência efetiva 12 no baseline).
- **H4:** a sequência de índices é determinística: \(i_k = (40503k + 12345) \bmod 65536\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, footprints, modelo de cache e custo das duas leituras |
| L2 | `verify_symbolic.py` | SymPy/Z3: pegadas 524288/4096 B, taxas 1 e 1/32, latências 12 e 43/16, ganho 192/43 > 4,4 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos: dois simuladores LRU independentes e tabela fatorada |
| L5 | `verify_axia.py` | `axia/testes/b0042_l1d_thrash.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 512 KiB vs 4 KiB, faltas 1024 -> 64, ganho 192/43 |
| L7 | `verify_regression.py` | Regressão global do ledger e da suíte Axia |

## Mecanismo

`axia/testes/b0042_l1d_thrash.ax` constrói a tabela real de 65536 f64 (512 KiB)
e as tabelas A e B de 256 f64, confere `T[0] = -639`, `T[65535] = 636` e
igualdade em todas as 1024 consultas determinísticas. Simula LRU 8-vias/64
conjuntos por distância de reuso em log append-only: baseline 1024 faltas em
1024 acessos; fatorado 64 faltas compulsórias em 2048 acessos. Calcula a
latência efetiva com o custo de duas leituras incluído e fixa os bits f64 de
`192/43`, `1`, `1/32` e `636`. `src/mecanismo.ax` repete o mecanismo e fixa o
mesmo ganho.

### Classificação honesta

`VERIFIED_BROKEN`: o thrashing é quebrado de frente pela fatoração da LUT em
duas tabelas que cabem na L1D, com queda de 1024 para 64 faltas. O custo de
duas leituras por consulta é contado explicitamente no ganho de 4,465x; a
dependência de a tabela ter posto aditivo é declarada.
