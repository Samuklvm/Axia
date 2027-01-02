# B-0040 — Dependência Serial de Fluxo de Bits em Decodificação Huffman / ANS sob SIMD

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Dependência Serial de Fluxo de Bits em Decodificação Huffman / ANS sob SIMD

### Natureza da afirmação

Um decodificador rANS clássico mantém um único estado inteiro \(x\) e um único
fluxo de bytes. Cada símbolo decodificado depende do estado anterior:

\[
\text{slot} = x \bmod M,\qquad
x' = f_s \left\lfloor \frac{x}{M} \right\rfloor + \text{slot} - c_s,
\qquad
M = 2^{12},\quad L = 2^{16}.
\]

Enquanto \(x' < L\), o decodificador consome bytes do fluxo. A cadeia de
dependência tem profundidade \(D_{\text{serial}} = N\) para \(N\) símbolos, o que
impede paralelismo SIMD direto dentro de um único estado. A mudança de
representação nativa adotada pela Axia divide a sequência de saída em \(S\)
subfluxos independentes intercalados por posição \(i \bmod S\), cada um com seu
próprio estado e fluxo de bytes:

\[
D_{\text{lanes}} = \left\lceil \frac{N}{S} \right\rceil,\qquad
G = \frac{D_{\text{serial}}}{D_{\text{lanes}}} = S
\quad (S \mid N).
\]

O trabalho total de decodificação continua \(N\) passos; o ganho é de
profundidade crítica (paralelismo de lane), não uma redução de operações.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | símbolos decodificados no teste | \(128\) | símbolo |
| \(S\) | subfluxos independentes (lanes) | \(4\) | — |
| \(\{f_s\}\) | frequências rANS dos 4 símbolos | \((2048,1024,512,512)\) | — |
| \(M=\sum f_s\) | base do estado rANS | \(4096\) | — |
| \(L\) | limite inferior de renormalização | \(65536\) | — |
| \(x\) | estado rANS | \(\mathbb{N}_{\ge L}\) | — |
| \(D\) | profundidade da cadeia de dependência | \(\mathbb{N}_{>0}\) | passo |
| \(G\) | ganho de profundidade \(D_{\text{serial}}/D_{\text{lanes}}\) | \(4\) | — |
| \(B_{\text{bytes}}\) | bytes codificados | 31 serial / 30 em 4 lanes | byte |

### Hipóteses

- **H1:** as frequências somam \(M=4096\), com \(c_0=0,c_1=2048,c_2=3072,c_3=3584\).
- **H2:** cada lane possui estado e fluxo de bytes próprios; a decodificação de
  um lane não depende de nenhum outro.
- **H3:** a ordem de saída é reconstruída por posição global \(i \bmod S\); o
  número de passos de decodificação por lane é \(N/S=32\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo rANS, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: soma das frequências, partição de slots, ganho \(S=4\), renormalização decrescente |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 fixos da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 sequências aleatórias e fronteiras em rANS serial e intercalado |
| L5 | `verify_axia.py` | `axia/testes/b0040_huffman_serial.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 128 passos seriais vs 4 lanes de 32, 31 vs 30 bytes, checksum 379 |
| L7 | `verify_regression.py` | Regressão global do ledger e da suíte Axia |

## Mecanismo

`axia/testes/b0040_huffman_serial.ax` codifica e decodifica \(N=128\) símbolos
reais com rANS (\(M=4096, L=65536\)) em um fluxo único (31 bytes) e em quatro
subfluxos intercalados por \(i \bmod 4\) (30 bytes no total, 7/8/8/7). Cada lane
é codificado em ordem reversa e decodificado para frente, conferindo símbolo a
símbolo contra a sequência original. O checksum ponderado por \(i \bmod 7\) é
379 nos dois caminhos, e a profundidade crítica cai de 128 para 32 (4x). O
`src/mecanismo.ax` repete o mecanismo em 32 símbolos (4 lanes de 8), confirma
a mesma sequência e fixa os bits f64 de `4.0`.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a dependência serial deixa de ser uma cadeia única
ao mudar a representação para 4 estados rANS independentes intercalados; a
decodificação é exata e a profundidade cai 4x, sem esconder que o total de
passos permanece 128 e que o formato exige um estado extra por lane.
