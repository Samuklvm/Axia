# B-0113 — Imposto de Reamostragem em Misturadores de Áudio em Software (WASAPI / PipeWire)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Imposto de Reamostragem em Misturadores de Áudio em Software (WASAPI / PipeWire)

### Natureza da afirmação

Misturadores em software precisam converter taxas de amostragem quando a fonte
não coincide com o formato do dispositivo. Para 44,1 kHz → 48 kHz a razão é
exata \(48000/44100=160/147\). Um resampler de convolução direta com \(L=32\)
taps reavalia os coeficientes a cada amostra de saída; a decomposição polifásica
pré-computa as 160 fases e reduz o custo por amostra:

\[
C_{\mathrm{ing}} = L\,c_{\mathrm{aval}} + 2L,\qquad
C_{\mathrm{poly}} = 2L,\qquad
S = \frac{C_{\mathrm{ing}}}{C_{\mathrm{poly}}} = \frac{c_{\mathrm{aval}}}{2}+1.
\]

Com \(L=32\) e \(c_{\mathrm{aval}}=16\) FLOPs, \(C_{\mathrm{ing}}=576\),
\(C_{\mathrm{poly}}=64\), \(S=9\). Em estéreo a 48 kHz: 55,296 MFLOP/s →
6,144 MFLOP/s. A tabela de fases custa \(160\cdot32\cdot16=81920\) FLOPs uma
única vez. O imposto de reamostragem é físico (sempre é preciso converter),
mas a representação polifásica o reduz em 9×.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(f_{\mathrm{out}}\) | taxa do dispositivo (48000) | \(\mathbb{Z}_{>0}\) | Hz |
| \(f_{\mathrm{in}}\) | taxa da fonte (44100) | \(\mathbb{Z}_{>0}\) | Hz |
| \(L\) | taps do filtro sinc (32) | \(\mathbb{Z}_{>0}\) | tap |
| \(c_{\mathrm{aval}}\) | FLOPs por avaliação de coeficiente (16) | \(\mathbb{R}_{>0}\) | FLOP |
| \(N_{\mathrm{fases}}\) | fases racionais \(160\) | \(\mathbb{Z}_{>0}\) | fase |
| \(C_{\mathrm{ing}},C_{\mathrm{poly}}\) | FLOPs por amostra/canal (576, 64) | \(\mathbb{R}_{>0}\) | FLOP |
| \(C_{\mathrm{tab}}\) | custo único da tabela (81920) | \(\mathbb{R}_{>0}\) | FLOP |
| \(W_{\mathrm{WASAPI}}\) | buffer shared 10 ms (480) | \(\mathbb{Z}_{>0}\) | frame |
| \(W_{\mathrm{PipeWire}}\) | quantum (1024) | \(\mathbb{Z}_{>0}\) | frame |

### Hipóteses

- **H1:** \(f_{\mathrm{out}}/f_{\mathrm{in}}=160/147\) e \(\gcd(147,160)=1\),
  logo a caminhada de fases \((k\cdot147)\bmod160\) visita as 160 fases.
- **H2:** cada MAC conta 2 FLOPs e cada avaliação de coeficiente custa 16 FLOPs.
- **H3:** polifase pré-computa \(160\times32\) coeficientes uma vez e usa 1 fase
  por amostra de saída, com 32 MACs.
- **H4:** WASAPI shared usa 10 ms = 480 frames; PipeWire usa quantum de 1024
  frames (21,333 ms) a 48 kHz.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, unidades, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: 576/64/9×, tabela 81920, fases coprimas e soma 12720 |
| L3 | `verify_numeric.py` | mpmath 100 dps + intervalo + dupla via e bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos de custos, razões e buffers |
| L5 | `verify_axia.py` | `axia/testes/b0113_audio_resample.ax` + `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 55,296→6,144 MFLOP/s (9×), 3 execuções |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0113_audio_resample.ax` verifica por força bruta as 25.600
comparações de pares de fases \((k\cdot147)\bmod160\), confirmando zero
colisões e soma dos resíduos 12720; calcula custos por amostra, totais
estéreo, tabela de 5120 coeficientes, ganho de 9× e amortização em 10 s
(61.521.920 FLOPs contra 552.960.000, ganho ≈8,988×), além dos buffers de 480
frames (WASAPI) e 1024 frames (PipeWire, ≈21,333 ms). `src/mecanismo.ax`
constrói a tabela de 160×32 coeficientes em laço real (soma exata 12797,5 em
potência de dois) e comprova o custo único de 81920 FLOPs. Tudo compilado e
executado pelo compilador nativo Axia.

### Classificação honesta

`VERIFIED_BROKEN`: o imposto de reamostragem cai 9× por amostra (e ≈8,988× em
10 s com a tabela amortizada) graças à representação polifásica; a conversão
de taxa e a latência de buffer (10 ms WASAPI, 21,333 ms PipeWire) permanecem
como custos físicos reais.
