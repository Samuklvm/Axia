# B-0044 — Sobrecarga de Desquantização Dinâmica em Tempo de Execução (Dequantization Compute Tax)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Sobrecarga de Desquantização Dinâmica em Tempo de Execução (Dequantization Compute Tax)

### Natureza da afirmação

Em GEMV/GEMM com pesos quantizados `q` e dequantização afim
\\(w = s q + z\\), o baseline materializa \\(w\\) e multiplica por \\(x\\) em cada
elemento. Pela distributividade,

\\[
\\sum_{c=0}^{N-1} (s q_c + z)x_c
= s \\sum_{c=0}^{N-1} q_c x_c + z \\sum_{c=0}^{N-1} x_c.
\\]

O termo \\(S_x = \\sum_c x_c\\) é independente da linha e é precomputado uma
única vez. No modelo de custo do teste, o baseline gasta 4 operações por
elemento (dequantizar e multiplicar) e o mecanismo gasta 2 por elemento no
produto interno, mais \\(N\\) para \\(S_x\\) e 3 por linha no fechamento:

\\[
O_{\\text{base}} = 4MN = 65536,\\qquad
O_{\\text{fus}} = 2MN + 3M + N = 33376,
\\]

\\[
S = \\frac{O_{\\text{base}}}{O_{\\text{fus}}}
= \\frac{65536}{33376} = \\frac{2048}{1043} \\approx 1{,}96357.
\\]

As operações de desquantização caem de \\(2MN = 32768\\) para \\(2M = 64\\),
redução de \\(512\\times\\). Com \\(s=1/4\\), \\(z=-1\\), \\(q\\in[-8,8]\\) e
\\(x\\in[-4,4]\\) inteiros, todos os produtos e somas são exatos em binário
(múltiplos de \\(1/4\\) dentro da mantissa), então o resultado fundido é
idêntico bit a bit ao baseline.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \\(M\\) | linhas da matriz de pesos | \\(32\\) (teste), \\(8\\) (mecanismo) | linha |
| \\(N\\) | colunas / ativações | \\(512\\) (teste), \\(128\\) (mecanismo) | coluna |
| \\(s\\) | escala de quantização | \\(1/4\\) | — |
| \\(z\\) | deslocamento (zero-point) | \\(-1\\) | — |
| \\(q_{r,c}\\) | peso quantizado | \\([-8,8]\\cap\\mathbb{Z}\\) | nível |
| \\(x_c\\) | ativação | \\([-4,4]\\cap\\mathbb{Z}\\) | valor |
| \\(S_x\\) | soma das ativações | \\(-1\\) (teste), \\(-4\\) (mec.) | valor |
| \\(O_{\\text{base}}\\) | operações baseline | \\(65536\\) | operação |
| \\(O_{\\text{fus}}\\) | operações fundidas | \\(33376\\) | operação |
| \\(S\\) | ganho de operações | \\(2048/1043\\) | — |
| \\(R_{\\text{deq}}\\) | redução das ops de desquantização | \\(512\\) | — |

### Hipóteses

- **H1:** \\(x_c = (7c+3)\\bmod 9 - 4\\) e
  \\(q_{r,c} = ((31r+11c+5)\\bmod 17)-8\\), determinísticos.
- **H2:** \\(s=1/4\\) e \\(z=-1\\) são diádicos; a avaliação em f64 é exata para
  todos os valores do lote, sem arredondamento.
- **H3:** o custo baseline é 4 ops/elemento (dequantização + produto) e o
  fundido é 2 ops/elemento no produto interno + \\(N\\) no setup + 3 ops/linha.
- **H4:** a soma \\(S_x\\) é reutilizada nas \\(M\\) linhas; não há recomputação.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, identidade distributiva, custos e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3: distributividade, linhas idênticas, ops 65536/33376, ganho 2048/1043 e redução 512x |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 fixos da Axia |
| L4 | `verify_adversarial.py` | ≥1.200 casos aleatórios em Fraction + lote determinístico 32x512 |
| L5 | `verify_axia.py` | `axia/testes/b0044_dequant_tax.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: soma 32.75, linha0 14.5, ops 65536→33376, dequant 32768→64 |
| L7 | `verify_regression.py` | Regressão global do ledger e da suíte Axia |

## Mecanismo

`axia/testes/b0044_dequant_tax.ax` constrói as ativações e pesos determinísticos
em Axia, calcula o baseline dequantizando e multiplicando cada elemento, e o
mecanismo com \\(S_x=-1\\) precomputado e fechamento
`s*dot + z*sx`. As 32 linhas coincidem bit a bit; a soma total é `32.75`, a linha
0 é `14.5`, as operações caem de 65536 para 33376 e as operações de
desquantização de 32768 para 64. O `src/mecanismo.ax` repete o mecanismo em
\\(M=8,N=128\\) (`S_x=-4`, linha0 `4.0`, ops 4096→2200, redução 128x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a desquantização deixa de ser uma etapa materializada
por elemento e passa a ser fundida algebricamente no produtor do produto interno,
com \\(S_x\\) pré-computado. O ganho de operações é 1,9636x no total (a
multiplicação \\(q\\cdot x\\) continua custando \\(2MN\\)), enquanto o imposto de
desquantização cai 512x. O mecanismo depende de escala/zero-point compartilhados
e de aritmética exata; para escalas não diádicas haveria diferença de
arredondamento a quantificar.
