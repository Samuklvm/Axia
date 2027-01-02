# B-0062 — Explosão de Memória de Cache de Shaders Descomprimidos em RAM e Disco

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Explosão de Memória de Cache de Shaders Descomprimidos em RAM e Disco

### Modelo quantitativo

Com \(N=\prod_j a_j\) permutações de features, binário compilado \(B_v\), um
módulo IR canônico \(B_{\text{ir}}\) e registro de especialização \(r\):

\[
M_{\text{bruto}} = N B_v, \qquad
M_{\text{compacto}} = B_{\text{ir}} + N r, \qquad
\rho = \frac{M_{\text{bruto}}}{M_{\text{compacto}}}.
\]

O armazenamento compacto só vence quando
\(N(B_v - r) \ge B_{\text{ir}}\); para \(N=1\) há custo explícito de
\(B_{\text{ir}} + r - B_v\). Para o conjunto quente \(U\):
\(M_{\text{quente}} = B_{\text{ir}} + U r\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Cenário | Unidade |
|---|---|---|---|
| \(N\) | variantes (2^20 booleanos) | 1 048 576 | — |
| \(B_v\) | binário compilado por variante | 49 152 (48 KiB) | B |
| \(B_{\text{ir}}\) | módulo IR único | 65 536 (64 KiB) | B |
| \(r\) | registro de especialização | 128 | B |
| \(U\) | variantes quentes | 4096 | — |
| \(M_{\text{bruto}}\) | cache sem compressão | 51 539 607 552 (48 GiB) | B |
| \(M_{\text{compacto}}\) | IR + registros | 134 283 264 (128,0625 MiB) | B |

### Hipóteses

- **H1:** cada variante compilada pesa 48 KiB; o registro guarda bitmask e
  constantes de patch em 128 B.
- **H2:** o runtime aplica o registro ao IR antes da criação do pipeline; o
  IR pesa 64 KiB uma vez por shader.
- **H3:** o crossover \(N(B_v-r)\ge B_{\text{ir}}\) é exato em inteiros:
  \(N=1\) não compensa (65 664 > 49 152) e \(N=2\) já compensa (65 792 < 98 304).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e unidades |
| L2 | `verify_symbolic.py` | 48 GiB, 128,0625 MiB, razões, crossover \(N=1,2\) e Z3 inteiro via SymPy/Z3 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios de eixos, tamanhos e conjunto quente |
| L5 | `verify_axia.py` | `axia/testes/b0062_shader_cache.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A: 48 GiB → 128,06 MiB (383,8×); quente 192 MiB → 576 KiB (341,3×) |
| L7 | `verify_regression.py` | Regressão global e auditoria (camada externa) |

## Mecanismo

`axia/testes/b0062_shader_cache.ax` multiplica em laço os 20 eixos booleanos
(1 048 576 variantes), calcula o cache bruto de 51 539 607 552 B (48 GiB
exatos) e o compacto de 134 283 264 B (128,0625 MiB), obtendo razão ~383,8× e
economia ~99,74%. Para o conjunto quente de 4096 variantes, 192 MiB caem para
576 KiB (razão exata 1024/3). Testa o crossover: \(N=1\) tem overhead de
16 512 B (1,336× maior) e \(N=2\) já compensa. `src/mecanismo.ax` especializa
256 variantes em 8 eixos, reduzindo 12 MiB a 96 KiB (128× exatos).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: trocar \(N\) binários compilados por um IR único
mais registros de especialização muda a representação do cache e reduz 48 GiB
a 128,06 MiB (383,8×), com o custo explícito de o runtime aplicar patches na
criação do pipeline e de \(N=1\) ficar 33,6% maior.
