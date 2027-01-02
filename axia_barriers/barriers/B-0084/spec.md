# B-0084 — Overhead de Encapsulamento de Protocolo USB (BOT / UASP Bandwidth Tax)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Overhead de Encapsulamento de Protocolo USB (BOT / UASP Bandwidth Tax)

### Natureza da afirmação

No protocolo USB Mass Storage Bulk-Only Transport (BOT), cada comando
serializa um Command Block Wrapper (CBW) de 31 B, o bloco de dados de
\(s\) bytes e um Command Status Wrapper (CSW) de 13 B, totalizando 44 B de
encapsulamento, além de um turnaround fixo `turn` por comando:

\[
T_{\text{BOT}} = \frac{s + 44}{R} + \text{turn}.
\]

No USB Attached SCSI (UASP), o comando e a resposta usam Information Units
(32 B + 16 B = 48 B de encapsulamento), mas o protocolo permite uma fila de
profundidade \(Q\) tags; o turnaround é amortizado por \(Q\):

\[
T_{\text{UASP}}(Q) = \frac{s + 48}{R} + \frac{\text{turn}}{Q}, \qquad
Q \ge 1.
\]

A banda efetiva é \(B_{\text{ef}} = s/T\), a eficiência de fio é
\(\varepsilon = B_{\text{ef}}/R = s/(T R)\) e o ganho é
\(G(Q) = T_{\text{BOT}}/T_{\text{UASP}}(Q)\). Para \(Q=1\),
\(T_{\text{UASP}}(1)-T_{\text{BOT}} = 4/R > 0\): o UASP é levemente mais
lento por causa dos 4 B extras de encapsulamento. Para \(Q>1\), a
amortização do turnaround pode superar esse custo; \(T_{\text{UASP}}\)
decresce estritamente com \(Q\) (\(dT/dQ = -\text{turn}/Q^2 < 0\)) e tende
a \((s+48)/R\) quando \(Q\to\infty\).

No cenário exato, \(s=4096\) B, \(R=400\times10^6\) B/s e
\(\text{turn}=25\,\mu\text{s}\). Então:

- **BOT:** \(T_{\text{BOT}} = 4140/400\times10^6 + 25\times10^{-6}
  = 10{,}35+25 = 35{,}35\,\mu\text{s}\);
  \(B_{\text{ef}} = 4096/35{,}35\,\mu\text{s} \approx 115{,}87\) MB/s
  (115 869 872,70 B/s); \(\varepsilon_{\text{BOT}} = 4096/14140 =
  1024/3535 \approx 0{,}2896747\).
- **UASP com \(Q=32\):** \(T_{\text{UASP}}(32) = 4144/400\times10^6 +
  25/32\,\mu\text{s} = 10{,}36+0{,}78125 = 11{,}14125\,\mu\text{s}\);
  \(B_{\text{ef}} \approx 367{,}64\) MB/s (367 642 768,99 B/s);
  \(\varepsilon_{\text{UASP}} = 4096/(11{,}14125\,\mu\text{s}\times
  400\times10^6) = 8192/8913 \approx 0{,}9191069\).
- **Ganho:** \(G(32) = 35{,}35/11{,}14125 = 28280/8913 \approx
  3{,}1728935\times\). Em \(Q=1\), \(T_{\text{UASP}}(1)=35{,}36\,\mu\text{s}\),
  10 ns pior que o BOT (\(4/R\)).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(s\) | tamanho do bloco de dados (4096) | \(\mathbb{N}_{>0}\) | B |
| \(R\) | taxa de fio USB (\(400\times10^6\)) | \(\mathbb{R}_{>0}\) | B/s |
| \(\text{turn}\) | turnaround por comando (25 µs = \(25\times10^{-6}\)) | \(\mathbb{R}_{>0}\) | s |
| \(Q\) | profundidade de tags UASP (32) | \(\mathbb{N}_{\ge1}\) | — |
| \(T_{\text{BOT}}\) | tempo por comando BOT (35,35 µs) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{UASP}}(Q)\) | tempo efetivo por comando UASP | \(\mathbb{R}_{>0}\) | s |
| \(B_{\text{BOT}},B_{\text{UASP}}\) | bandas efetivas (115,87 / 367,64 MB/s) | \(\mathbb{R}_{>0}\) | B/s |
| \(\varepsilon=s/(TR)\) | eficiência de fio (28,97% / 91,91%) | \((0,1)\) | — |
| \(G=T_{\text{BOT}}/T_{\text{UASP}}\) | ganho UASP/BOT (28280/8913) | \(\mathbb{R}_{>0}\) | — |
| \(T_{\text{UASP}}(1)\) | UASP sem fila (35,36 µs) | \(\mathbb{R}_{>0}\) | s |

### Hipóteses

- **H1:** o enlace entrega \(R=400\) MB/s de taxa de fio e cada comando
  transfere um bloco de 4096 B mais o encapsulamento do protocolo.
- **H2:** BOT é estritamente serial: um comando por vez, com CBW 31 B +
  CSW 13 B = 44 B e turnaround integral de 25 µs por comando.
- **H3:** UASP usa IU de comando 32 B e resposta 16 B (48 B) e mantém até
  \(Q=32\) comandos em voo, de modo que o turnaround é dividido por \(Q\);
  não há outros custos de fila.
- **H4:** o cenário é determinístico e os tempos são somas exatas de
  transmissão e turnaround; a banda efetiva nunca excede \(R\).

### Cenas exatas

1. **BOT serial:** 35,35 µs/comando, 115,87 MB/s, eficiência 28,97%.
2. **UASP \(Q=32\):** 11,14125 µs/comando, 367,64 MB/s, eficiência 91,91%,
   ganho 3,1728935×.
3. **UASP \(Q=1\):** 35,36 µs/comando, 10 ns pior que BOT; confirma que o
   ganho vem do pipeline, não dos 4 B extras.
4. **Fronteira:** \(Q=1\ldots32\) decresce monotonicamente e
   \(B_{\text{ef}}(Q)<R\) sempre.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(T_{\text{UASP}}(1)-T_{\text{BOT}}=4/R\), \(dT/dQ<0\), limite, ganho, eficiências, cena 28280/8913 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios \((s,R,\text{turn},Q)\), monotonicidade, fronteiras \(Q=1/32/64\), teto \(B_{\text{ef}}<R\) |
| L5 | `verify_axia.py` | `axia/testes/b0084_usb_bot_uasp.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: varredura real de \(Q=1\ldots32\), baseline BOT vs UASP \(Q=32\), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia real `axia/testes/b0084_usb_bot_uasp.ax` implementa
`tempo_bot` (31 + 13 = 44 B de protocolo) e `tempo_uasp` (32 + 16 = 48 B),
calcula \(T_{\text{BOT}}\), confirma que UASP em \(Q=1\) é pior e que a
diferença é de 10 ns, e executa um laço real `qi` de 1 a 32 escolhendo o
menor tempo e a maior banda efetiva. Afirma `melhor_q == 32`, as faixas de
\(T_{\text{UASP}}\), banda efetiva, ganho, eficiências de fio e bytes de
quadro (4140 e 4144), e fixa os bits f64 na linha `BITS`. O
`src/mecanismo.ax` refaz a varredura \(Q=1\ldots32\), afirma `melhor_q == 32`,
\(3{,}17<G<3{,}18\) e \(\varepsilon_{\text{UASP}}>0{,}919\), e imprime os
bits do ganho, das bandas efetivas, da eficiência e o inteiro 32 na linha
`MECANISMO`. O pipeline UASP com 32 tags supera o encapsulamento extra de
4 B e a serialização do BOT.

### Classificação honesta

`VERIFIED_BROKEN`: no cenário de blocos de 4 KiB com \(R=400\) MB/s e
turnaround de 25 µs, UASP com fila \(Q=32\) quebra a taxa do BOT (3,1729×
de ganho, eficiência de fio de 28,97% para 91,91%). O custo de fio e o
turnaround não são eliminados: \(B_{\text{ef}}<R\) e em \(Q=1\) o UASP é
efetivamente 10 ns mais lento que o BOT.
