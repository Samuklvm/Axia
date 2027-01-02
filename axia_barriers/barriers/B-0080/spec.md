# B-0080 — Sobrecarga de Descritores em Scatter-Gather DMA Não-Contíguo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Sobrecarga de Descritores em Scatter-Gather DMA Não-Contíguo

### Natureza da afirmação

Uma transferência scatter-gather de \(S\) bytes dividida em \(N\) segmentos
não-contíguos exige um descritor por segmento. Se cada descritor custa
\(c_d\) segundos de processamento e a banda de payload é \(B\), o tempo total
é a soma do tempo de payload e do tempo de descritores:

\[
t_{\text{payload}} = \frac{S}{B}, \qquad
t_{\text{desc}} = N\,c_d, \qquad
T_{\text{SG}} = t_{\text{payload}} + t_{\text{desc}}.
\]

Define-se a razão de sobrecarga \(\rho = t_{\text{desc}}/t_{\text{payload}}\)
e a fração do tempo gasta em descritores
\(\eta = t_{\text{desc}}/T_{\text{SG}} = \rho/(1+\rho)\). A banda efetiva é
\(B_{\text{eff}} = S/T_{\text{SG}}\). Coalescer os segmentos num único buffer
contíguo reduz \(N\) para 1:

\[
T_1 = \frac{S}{B} + c_d, \qquad G = \frac{T_{\text{SG}}}{T_1}.
\]

No cenário exato, \(S = 1\,\text{MiB} = 1\,048\,576\,\text{B}\),
\(N = 256\) segmentos de 4 KiB, \(c_d = 48\,\text{ns}\) e
\(B = 6{,}4\times10^9\,\text{B/s}\). Logo
\(t_{\text{payload}} = 163{,}84\,\mu\text{s}\),
\(t_{\text{desc}} = 256\times48\,\text{ns} = 12{,}288\,\mu\text{s}\),
\(T_{\text{SG}} = 176{,}128\,\mu\text{s}\),
\(\rho = 3/40 = 0{,}075\),
\(\eta = 3/43 \approx 0{,}06976744\), \(B_{\text{eff}} \approx 5{,}953488372\)
GB/s e \(256\times16 = 4096\) B de descritores. Com 1 descritor contíguo,
\(T_1 = 163{,}888\,\mu\text{s}\) e \(G \approx 1{,}0746851508\times\).
A sobrecarga de descritores é real e mensurável, porém limitada: a
coalescência elimina \(255\) dos \(256\) descritores, mas não elimina o
tempo físico de payload \(S/B\), que domina \(93{,}02\%\) do tempo.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | payload total (1 MiB = 1.048.576) | \(\mathbb{R}_{>0}\) | B |
| \(N\) | número de segmentos/descritores (256) | \(\mathbb{N}_{\ge1}\) | — |
| \(c_d\) | custo por descritor (48) | \(\mathbb{R}_{>0}\) | s |
| \(B\) | banda de payload (\(6{,}4\times10^9\)) | \(\mathbb{R}_{>0}\) | B/s |
| \(t_{\text{payload}}=S/B\) | tempo de transferência útil | \(\mathbb{R}_{>0}\) | s |
| \(t_{\text{desc}}=Nc_d\) | tempo total de descritores | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{SG}}\) | tempo total scatter-gather | \(\mathbb{R}_{>0}\) | s |
| \(\rho=t_{\text{desc}}/t_{\text{payload}}\) | razão de sobrecarga (3/40) | \(\mathbb{R}_{>0}\) | — |
| \(\eta=\rho/(1+\rho)\) | fração de tempo em descritores (3/43) | \((0,1)\) | — |
| \(B_{\text{eff}}=S/T_{\text{SG}}\) | banda efetiva (5,953 GB/s) | \(\mathbb{R}_{>0}\) | B/s |
| \(T_1=S/B+c_d\) | tempo com 1 descritor coalescido | \(\mathbb{R}_{>0}\) | s |
| \(G=T_{\text{SG}}/T_1\) | ganho da coalescência (1,074685) | \(\mathbb{R}_{>1}\) | — |
| \(d_b=16N\) | bytes de descritores (4096) | \(\mathbb{N}_{\ge1}\) | B |

### Hipóteses

- **H1:** o payload de 1 MiB está dividido em exatamente 256 segmentos de
  4096 B, cada um exigindo um descritor próprio de 16 B.
- **H2:** cada descritor acrescenta \(c_d = 48\) ns de processamento
  (busca, programação e conclusão), aditivo ao tempo de payload, sem
  sobreposição escondida.
- **H3:** a banda de payload é \(B = 6{,}4\) GB/s e independe do número de
  descritores; o custo de dados de descritor é contabilizado por
  \(16N\) bytes.
- **H4:** a coalescência copia/reorganiza os 256 segmentos num único buffer
  contíguo, reduzindo \(N\) a 1 e os descritores a 16 B, sem alterar \(S\)
  nem \(B\).
- **H5:** o modelo é determinístico e de contadores exatos; não há mock nem
  latência oculta.

### Cenas exatas

1. **Baseline scatter-gather:** \(t_{\text{payload}}=163{,}84\,\mu\text{s}\),
   \(t_{\text{desc}}=12{,}288\,\mu\text{s}\), \(T_{\text{SG}}=176{,}128\,\mu\text{s}\),
   \(\rho=0{,}075\), \(\eta=3/43\approx0{,}06976744\),
   \(B_{\text{eff}}=5{,}953488372093023\times10^9\) B/s e 4096 B de descritores.
2. **Mecanismo coalescido:** 1 descritor contíguo,
   \(T_1=163{,}888\,\mu\text{s}\), \(G=1{,}0746851508347164\times\).
3. **Limite físico:** \(T_{\text{SG}}>S/B=163{,}84\,\mu\text{s}\) e
   \(B_{\text{eff}}<B=6{,}4\) GB/s; mesmo com \(N=1\) resta o custo de um
   descritor.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: identidades de \(\rho\), \(\eta\), \(B_{\text{eff}}\), \(G\), aritmética inteira e desigualdades \(0<\rho<1\), \(0<\eta<1/2\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios e fronteiras tentando violar tetos de sobrecarga |
| L5 | `verify_axia.py` | `axia/testes/b0080_dma_descriptors.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: baseline 256 descritores (176,128 µs) vs coalescido 1 descritor (163,888 µs), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia real `axia/testes/b0080_dma_descriptors.ax` conta os
descritores com a função `conta_descritores`, percorre em laço os 256
descritores somando `bytes_desc` (4096 B) e `td` (12,288 µs), calcula
\(t_{\text{payload}}\), \(T_{\text{SG}}\), \(\rho\), \(\eta\) e
\(B_{\text{eff}}\) e afirma os invariantes de cobertura e de faixa. Em
seguida executa a coalescência: o laço consome o payload e produz
`n_coal == 1`, calcula \(T_1 = t_{\text{payload}} + c_d\), a redução de
descritores e o ganho \(1{,}074685\times\), e fixa os bits f64 de todos os
valores na linha `BITS`. O `src/mecanismo.ax` repete o laço dos 256
descritores e a coalescência, afirma \(n=256\), `desc_b=4096`,
\(1{,}074<G<1{,}075\), \(T_1<T_{\text{SG}}\) e \(\eta\approx0{,}06977\), e
imprime os bits do ganho, \(\eta\) e \(B_{\text{eff}}\). Nada de mock:
ambos os programas são compilados pelo compilador nativo Axia e executados.

### Classificação honesta

`VERIFIED_BROKEN`: para este padrão de 256 segmentos de 4 KiB, a
coalescência em buffer contíguo quebra a sobrecarga de descritores
(1,074685× medido em contadores exatos, 4096 B → 16 B de descritores). O
teto físico \(T\ge S/B\) e a banda \(B_{\text{eff}}\le B\) permanecem
explícitos; nenhuma banda é criada.
