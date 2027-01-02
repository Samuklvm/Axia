# B-0055 — Imposto de I/O de Drivers de Minifiltro e Antivírus em Tempo Real

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Imposto de I/O de Drivers de Minifiltro e Antivírus em Tempo Real

### Natureza da afirmação

Minifiltros de sistema de arquivos (antivírus/EDR em tempo real) interceptam
cada abertura/leitura, executam callback com lookup de reputação e varrem o
conteúdo antes de liberar a I/O. Em cargas com repetição de arquivos (builds,
imports, assets), o mesmo conteúdo é aberto várias vezes e varrido de novo a
cada abertura — amplificação de leitura. O imposto é um custo determinístico
de engenharia de I/O; cache por hash de conteúdo e reputação reduzem a
varredura sem removê-la para arquivos novos, não é lei física.

Modelo com \(N\) aberturas, \(U=N/A\) arquivos únicos (amplificação \(A\)),
tamanho \(s\), taxa de varredura \(v_s\), callback \(c_{\text{cb}}\) e lookup de
cache \(c_{\text{cache}}\):

\[
p = c_{\text{cb}} + \frac{s}{v_s}\cdot 10^6\ \ (\mu\text{s/arquivo único}),
\]

\[
T_{\text{nativo}} = \frac{N\,s}{v_d}\cdot 1000 + \frac{N\,c_{\text{open}}}{1000}\ \ (\text{ms}),
\]

\[
O_{\text{base}} = \frac{N\,p}{1000},\qquad
O_{\text{axia}} = \frac{U\,p + (N-U)\,c_{\text{cache}}}{1000},
\]

\[
T_{\text{base}} = T_{\text{nativo}} + O_{\text{base}},\qquad
T_{\text{axia}} = T_{\text{nativo}} + O_{\text{axia}},
\]

\[
G = \frac{T_{\text{base}}}{T_{\text{axia}}},\qquad
R_O = \frac{O_{\text{base}}}{O_{\text{axia}}},\qquad
H = \frac{N-U}{N}.
\]

A contagem de únicos em laço é \(U=\lceil N/A\rceil\); no cenário
\(N=5000, A=5\) são 1000 únicos e 4000 acertos (\(H=0{,}8\)).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | aberturas/leituras no lote (5000) | \(\mathbb{N}_{\ge1}\) | ops |
| \(U\) | arquivos únicos (\(\lceil N/A\rceil=1000\)) | \(\mathbb{N}_{\ge1}\) | arquivos |
| \(A\) | amplificação de leitura (5) | \(\mathbb{N}_{\ge1}\) | ops/arquivo |
| \(s\) | tamanho por arquivo (0,5) | \(\mathbb{R}_{>0}\) | MB |
| \(v_s\) | taxa de varredura do scanner (1200) | \(\mathbb{R}_{>0}\) | MB/s |
| \(c_{\text{cb}}\) | custo de callback do minifiltro (35) | \(\mathbb{R}_{>0}\) | µs |
| \(p\) | custo por arquivo único (451,6667) | \(\mathbb{R}_{>0}\) | µs |
| \(c_{\text{cache}}\) | lookup de cache por hash (5) | \(\mathbb{R}_{>0}\) | µs |
| \(v_d\) | banda do disco (3000) | \(\mathbb{R}_{>0}\) | MB/s |
| \(c_{\text{open}}\) | custo de abertura do SO (10) | \(\mathbb{R}_{>0}\) | µs |
| \(T_{\text{nativo}}\) | piso sem AV (883,3333) | \(\mathbb{R}_{>0}\) | ms |
| \(O_{\text{base}},O_{\text{axia}}\) | imposto de varredura (2258,33 → 471,67) | \(\mathbb{R}_{>0}\) | ms |
| \(T_{\text{base}},T_{\text{axia}}\) | totais (3141,67 → 1355,0) | \(\mathbb{R}_{>0}\) | ms |
| \(G\) | ganho total (2,31857…) | \(\mathbb{R}_{>1}\) | — |
| \(R_O\) | redução do imposto (4,78799…) | \(\mathbb{R}_{>1}\) | — |
| \(H\) | taxa de acerto do cache (0,8) | \(0<H<1\) | — |

### Cenário exato

- \(p = 35 + 0{,}5/1200\times10^6 = 35 + 1250/3 = 1355/3 = 451{,}666667\) µs;
- \(T_{\text{nativo}} = 5000\times0{,}5/3000\times1000 + 5000\times10/1000 = 2500/3 + 50 = 2650/3 = 883{,}333333\) ms;
- \(O_{\text{base}} = 5000\times(1355/3)/1000 = 6775/3 = 2258{,}333333\) ms;
- \(T_{\text{base}} = 2650/3 + 6775/3 = 9425/3 = 3141{,}666667\) ms (3,5566× o piso nativo);
- \(O_{\text{axia}} = 1000\times(1355/3)/1000 + 4000\times5/1000 = 1355/3 + 20 = 1415/3 = 471{,}666667\) ms;
- \(T_{\text{axia}} = 2650/3 + 1415/3 = 4065/3 = 1355{,}0\) ms (1,5340× o piso nativo);
- \(G = (9425/3)/1355 = 1885/813 = 2{,}318573\ldots\times\);
- \(R_O = (6775/3)/(1415/3) = 1355/283 = 4{,}787986\ldots\times\);
- \(H = 4000/5000 = 0{,}8\) (80% de acertos); os 1000 únicos ainda são 100% varridos.

### Hipóteses

- **H1:** o disco entrega 3000 MB/s e cada arquivo tem 0,5 MB; a abertura custa
  10 µs no SO e o piso nativo não inclui o minifiltro.
- **H2:** o minifiltro paga 35 µs de callback mais a varredura completa de
  0,5 MB a 1200 MB/s por abertura no baseline.
- **H3:** há 5000 aberturas de 1000 arquivos únicos (cada arquivo aberto 5 vezes);
  o cache por hash de conteúdo + reputação acerta as 4000 repetições a 5 µs
  cada, mas falha nos 1000 primeiros encontros, que pagam a varredura completa.
- **H4:** o cache não é fé cega: conteúdo novo/desconhecido continua sendo
  varrido; a taxa de acerto é limitada pela taxa de repetição da carga.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: identidades de \(O_{\text{base}}-O_{\text{axia}}\), frações 1355/3, 6775/3, 1885/813, 1355/283; Z3: ordem dos totais e ganhos |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 do teste Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios/fronteira com seed fixa atacando cache gratuito, varredura zero e contagem de únicos |
| L5 | `verify_axia.py` | `axia/testes/b0055_minifilter_io.ax` e `src/mecanismo.ax` compilados/executados via `safe_runner` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 3141,67 ms → 1355,0 ms (2,3186×), imposto 4,788× menor, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente exigidas pelo protocolo de 7 camadas |

## Mecanismo

O teste Axia real `axia/testes/b0055_minifilter_io.ax` conta únicos com
`conta_unicos(total, amplificacao)` (laço `para i em intervalo(0, total)` e
`se i % amplificacao == 0`), confirmando 1000 únicos em 5000 aberturas. Calcula
`por_arquivo_us = callback_us + tamanho_mb / taxa_scanner_mb_s * 1000000.0`,
acumula o imposto baseline em 5 grupos de 1000 aberturas (laço real somando
`1000 * por_arquivo_us`) e o imposto Axia em 5 grupos de 200 únicos varridos +
800 acertos de cache (laço real). Soma piso nativo (disco + abertura), totais,
ganho, redução do imposto e taxa de acerto; afirma que o baseline passa de 3× o
piso nativo, que o mecanismo fica abaixo de 1,6× o piso, que os novos arquivos
ainda são varridos (`axia_oh_ms > 0`) e imprime `BITS` com bits f64
determinísticos verificados contra mpmath de 100 dígitos. `src/mecanismo.ax`
reconstrói os mesmos laços e fixa os bits de total base/Axia, ganho total e
redução do imposto.

### Classificação honesta

`VERIFIED_BROKEN`: o cache por hash de conteúdo + reputação corta o imposto de
2258,33 ms para 471,67 ms (4,78799×), reduz o total de 3141,67 ms para 1355,0 ms
(2,31857×; desaceleração cai de 3,5566× para 1,5340× sobre o piso nativo) com
80% de acertos. O imposto não some: os 1000 arquivos únicos ainda pagam 100% da
varredura (451,67 ms), o piso de disco/abertura de 883,33 ms permanece e uma
carga sem repetição (ou malware inédito) pagaria o custo integral; o cache é uma
redução de trabalho redundante, não uma remoção do minifiltro.
