# B-0092 — Desperdício de Memória UTF-16 vs UTF-8 em Runtimes Gerenciados

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Desperdício de Memória UTF-16 vs UTF-8 em Runtimes Gerenciados

### Natureza da afirmação

Runtimes gerenciados (JVM, CLR, JS engines) historicamente representam strings
em UTF-16: 2 bytes por unidade de código de 16 bits, mais cabeçalho de objeto.
Uma representação compacta byte-nativa em UTF-8 usa 1 byte para ASCII
(\(U+0000\)–\(U+007F\)), 2 bytes para \(U+0080\)–\(U+07FF\), 3 bytes para
\(U+0800\)–\(U+FFFF\) e 4 bytes para \(U+10000\)–\(U+10FFFF\). Para \(L\)
caracteres e cabeçalhos \(h_{16},h_8\):

\[
M_{16} = 2L + h_{16}, \qquad
M_8(\text{cp}) = \ell_{\text{utf8}}(\text{cp}) + h_8,
\]

\[
SR = \frac{\sum_i M_{16,i}}{\sum_i M_{8,i}}, \qquad
\text{economia} = 1 - \frac{1}{SR}.
\]

No corpus de 100.000 strings de \(L=32\): 85.000 ASCII (32 B), 10.000 Latin-1
(U+00E9, 64 B) e 5.000 CJK (U+4E2D, 96 B). Com \(h_{16}=24\) e \(h_8=8\):
UTF-16 total = \(100.000\cdot(64+24)=8.800.000\) B; UTF-8 total =
\(85.000\cdot40+10.000\cdot72+5.000\cdot104=4.640.000\) B; razão \(55/29\approx1{,}8966\times\);
economia de 4.160.000 B (47,27%). Só o payload (sem cabeçalhos) dá \(5/3\approx1{,}667\times\).
Escopo honesto: para texto CJK puro (3 B/cp em UTF-8 contra 2 B/unidade em
UTF-16) ou emoji (4 B/cp contra par substituto de 4 B), UTF-8 pode não economizar;
o ganho depende da distribuição de pontos de código.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(L\) | comprimento em pontos de código (32) | \(\mathbb{N}_{>0}\) | cp |
| \(h_{16},h_8\) | cabeçalhos por string (24, 8) | \(\mathbb{N}_{\ge0}\) | B |
| \(\ell_{\text{utf8}}(\text{cp})\) | bytes UTF-8 do ponto de código | \(\{1,2,3,4\}\) | B |
| \(n_a,n_l,n_c\) | contagens ASCII/Latin-1/CJK (85k,10k,5k) | \(\mathbb{N}\) | strings |
| \(M_{16}\) | bytes por string UTF-16 | \(\mathbb{R}_{>0}\) | B |
| \(M_8\) | bytes por string UTF-8 | \(\mathbb{R}_{>0}\) | B |
| \(SR\) | razão de memória UTF-16 / UTF-8 | \(\mathbb{R}_{>0}\) | — |
| \(E\) | bytes economizados | \(\mathbb{R}\) | B |

### Hipóteses

- **H1:** cada string UTF-16 ocupa \(2L+h_{16}\) bytes com \(h_{16}=24\) B
  (cabeçalho de objeto + array de chars).
- **H2:** a representação Axia byte-nativa compacta ocupa \(\ell_{\text{utf8}}\) bytes
  de payload mais \(h_8=8\) B de cabeçalho.
- **H3:** o corpus é composto de pontos de código BMP (ASCII, Latin-1 e CJK),
  sem pares substitutos; a codificação UTF-8 segue as fronteiras exatas.
- **H4:** a comparação contabiliza cabeçalhos dos dois lados; não compara payload
  puro contra objeto completo.

### Cenas exatas

1. **ASCII puro:** 64 B UTF-16 vs 32 B payload UTF-8; com cabeçalhos 88 B vs 40 B.
2. **Latin-1 (U+00E9):** 64 B UTF-16 vs 64 B payload UTF-8; cabeçalhos 88 vs 72 B.
3. **CJK (U+4E2D):** 64 B UTF-16 vs 96 B payload UTF-8; cabeçalhos 88 vs 104 B.
4. **Corpus misto:** 8.800.000 B vs 4.640.000 B; razão 55/29; economia 4.160.000 B (26/55).
5. **Payload puro:** 6.400.000 B vs 3.840.000 B; razão 5/3; média 38,4 B/string.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, hipóteses, escopo honesto e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: totais, razão 55/29, payload 5/3, partição Unicode 0x110000; Z3: fronteiras de bytes e identidade 29·8,8M = 55·4,64M |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥2.000 casos: 1.200 pontos de código/fronteiras e 1.200 corpora com categorias variadas, incluindo casos onde UTF-8 é maior |
| L5 | `verify_axia.py` | `axia/testes/b0092_utf16_waste.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 8,8 MB → 4,64 MB, economia 47,27%, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria |

## Mecanismo

`axia/testes/b0092_utf16_waste.ax` implementa `bytes_utf8(cp)` com as quatro
fronteiras exatas, `payload_utf8(cp, len)` por laço e percorre em laço real
100.000 strings classificadas em ASCII/Latin-1/CJK, somando os totais UTF-16 e
UTF-8 com cabeçalhos; fixa bits f64 da razão, economia e médias. `src/mecanismo.ax`
repete a contagem calculando o payload ponto a ponto em laço de 32 posições para
cada string e confirma 85.000 strings ASCII compactadas, 8,8 MB → 4,64 MB e a
razão 1,8966×. O mecanismo é a representação nativa em bytes UTF-8 (sem array de
16 bits por caractere); o ganho depende do corpus e é declarado explicitamente.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: trocar UTF-16 por representação byte-nativa UTF-8 com
cabeçalho compacto reduz a memória de 8,8 MB para 4,64 MB no corpus misto
(1,8966×, 47,27%) com contadores exatos; para texto CJK puro ou emoji o ganho
pode inverter, e isso é registrado sem esconder o custo.
