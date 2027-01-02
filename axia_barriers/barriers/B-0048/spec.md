# B-0048 — Imposto de Tradução de APIs Gráficas (DXVK / VKD3D / MoltenVK / ANGLE Overhead)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Imposto de Tradução de APIs Gráficas (DXVK / VKD3D / MoltenVK / ANGLE Overhead)

### Natureza da afirmação

Camadas de tradução de APIs gráficas — DXVK e VKD3D (Direct3D → Vulkan), MoltenVK
(Vulkan → Metal) e ANGLE (OpenGL ES → Vulkan/Metal) — traduzem chamadas de API em
tempo de execução. Cada desenho paga marshaling de argumentos e emissão de comandos;
cada mudança de estado/descritor sem cache paga tradução completa; cada submissão
individual paga um custo de lote; e pipelines não cacheados pagam compilação de
shader (hitch). O imposto é um custo de engenharia real e mensurável em contadores
determinísticos, não uma lei física.

Modelo determinístico por quadro, com \(N\) desenhos, custo de chamada \(c_{\text{call}}\),
custo de tradução de estado/descritor \(c_{\text{state}}\), custo de submissão
\(c_{\text{batch}}\) (todos em µs) e agrupamento \(b\) desenhos por lote:

\[
O_{\text{base}} = N\,(c_{\text{call}} + c_{\text{state}} + c_{\text{batch}}), \qquad
O_{\text{axia}} = N\,c_{\text{call}} + \frac{N}{b}\,(c_{\text{state}} + c_{\text{batch}}),
\]

\[
T = T_{\text{gpu}} + \frac{O}{1000}\ \text{ms}, \qquad
\text{FPS} = \frac{1000}{T}, \qquad
G = \frac{T_{\text{base}}}{T_{\text{axia}}}, \qquad
R = \frac{O_{\text{base}}}{O_{\text{axia}}}.
\]

O número de lotes inteiro é \(\lceil N/b \rceil\); no cenário \(N=2000\) e \(b=8\)
são exatamente \(250\) lotes. A compilação de pipelines é modelada por \(P\)
pipelines únicos a \(t_{\text{pipe}}=9{,}5\) ms cada: sem cache
\(P\,t_{\text{pipe}}\), com cache de 8:1 apenas \((P/8)\,t_{\text{pipe}}\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | chamadas de desenho por quadro (cenário: 2000) | \(\mathbb{N}_{\ge1}\) | draws/frame |
| \(c_{\text{call}}\) | custo de tradução por chamada (0,8) | \(\mathbb{R}_{>0}\) | µs/draw |
| \(c_{\text{state}}\) | custo de traduzir estado/descritor em miss (1,2) | \(\mathbb{R}_{>0}\) | µs/miss |
| \(c_{\text{batch}}\) | custo de submissão de lote (0,5) | \(\mathbb{R}_{>0}\) | µs/lote |
| \(b\) | desenhos por lote e bloco de cache (8) | \(\mathbb{N}_{\ge2}\) | draws/lote |
| \(T_{\text{gpu}}\) | tempo de renderização na GPU (12,0) | \(\mathbb{R}_{>0}\) | ms |
| \(O_{\text{base}}, O_{\text{axia}}\) | imposto de tradução por quadro | \(\mathbb{R}_{>0}\) | µs |
| \(T_{\text{base}}, T_{\text{axia}}\) | tempo de quadro | \(\mathbb{R}_{>0}\) | ms |
| \(P\) | pipelines únicos (64) | \(\mathbb{N}_{\ge1}\) | — |
| \(t_{\text{pipe}}\) | custo de compilação por pipeline (9,5) | \(\mathbb{R}_{>0}\) | ms |
| \(G\) | ganho de FPS/quadro | \(\mathbb{R}_{>1}\) | — |
| \(R\) | redução do imposto de tradução | \(\mathbb{R}_{>1}\) | — |

### Cenário exato

\(N=2000\), \(c_{\text{call}}=0{,}8\), \(c_{\text{state}}=1{,}2\), \(c_{\text{batch}}=0{,}5\),
\(b=8\), \(T_{\text{gpu}}=12{,}0\) ms, \(P=64\), \(t_{\text{pipe}}=9{,}5\) ms:

- \(O_{\text{base}} = 2000 \times 2{,}5 = 5000\) µs \(= 5{,}0\) ms;
- \(O_{\text{axia}} = 2000 \times 0{,}8 + 250 \times 1{,}7 = 1600 + 425 = 2025\) µs \(= 2{,}025\) ms;
- \(T_{\text{base}} = 12 + 5 = 17{,}0\) ms (\(58{,}8235\) FPS) \(> 16{,}6667\) ms (orçamento de 60 Hz);
- \(T_{\text{axia}} = 12 + 2{,}025 = 14{,}025\) ms (\(71{,}3012\) FPS) \(< 16{,}6667\) ms;
- \(G = 17{,}0 / 14{,}025 = 40/33 = 1{,}212121\ldots\) (ganho de 21,2%);
- \(R = 5000 / 2025 = 200/81 = 2{,}469136\ldots\) (imposto 2,47× menor);
- pipelines: \(64 \times 9{,}5 = 608\) ms de hitch vs \(8 \times 9{,}5 = 76\) ms (8× menor).

### Hipóteses

- **H1:** o tempo de GPU \(T_{\text{gpu}}=12\) ms é independente da tradução de CPU.
- **H2:** no baseline cada desenho traduz estado e submete individualmente.
- **H3:** o cache de estado/descritores acerta \(7/8\) dos desenhos; um bloco de 8
  paga exatamente uma tradução de estado e uma submissão.
- **H4:** o cache de pipelines reaproveita 7 de cada 8 pipelines únicos; a
  compilação restante é custo real e contabilizado.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: identidade \(O_{\text{base}}-O_{\text{axia}}\), ganhos \(40/33\), \(200/81\), pipeline 8×; Z3: desigualdades lineares e cenário |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 do teste Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios/fronteira com seed fixa tentando violar o imposto e o orçamento de 60 Hz |
| L5 | `verify_axia.py` | `axia/testes/b0048_api_translation.ax` e `src/mecanismo.ax` compilados/executados via `safe_runner` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: baseline 17,0 ms (58,82 FPS) vs Axia 14,025 ms (71,30 FPS), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente exigidas pelo protocolo de 7 camadas |

## Mecanismo

O núcleo Axia executa código nativo compilado pelo Core 0.26.0-dev. O teste real
`axia/testes/b0048_api_translation.ax` implementa `conta_lotes(n, bloco)` com laço
em `intervalo(0, n)` e `se i % bloco == 0`, e duas funções de custo: a ingênua
(`conta_lotes(n,1) * (c_call+c_state+c_batch)`) e a mecanizada
(`n*c_call + conta_lotes(n,8)*(c_state+c_batch)`). Calcula quadro, FPS, ganhos e
hitch de pipelines, afirma as invariantes (5000 µs, 250 lotes, baseline acima de
60 Hz, mecanismo abaixo, ganho 8× no cache de pipelines) e imprime a linha `BITS`
com os padrões f64 determinísticos verificados contra referências mpmath de 100
dígitos. O programa `src/mecanismo.ax` repete o mecanismo de forma independente e
fixa os bits de `oh_base`, `oh_ax`, ganho de quadro, redução de imposto e ganho de
pipelines.

### Classificação honesta

`VERIFIED_BROKEN`: o imposto de tradução é atacado de frente por cache de
estado/descritores e submissão em lotes de 8, reduzindo o custo de tradução de
5000 µs para 2025 µs por quadro (2,469×), o hitch de compilação de 608 ms para
76 ms (8×) e o tempo de quadro de 17,0 ms para 14,025 ms (1,212× FPS). O custo
não é eliminado: a GPU continua com 12,0 ms e ainda restam 2025 µs de tradução por
quadro; cachear não cria hardware nativo nem remove a camada de tradução.
