# Hipótese Científica — `EXP-002 run_05`: `SparseBanach-IsoCSD` (Fusão Isotrópica Definitiva)

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco` (`run_05`)
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md) (Adendo v5)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01/`, `run_02/`, `run_03/`, `run_04/`
- **Seeds Fixas:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-17

## 1. Diagnóstico que motiva a rodada

A `run_04` confirmou B4 (`48/48`), C4 (economia `68–75%`, núcleo `-86,9%/-69,4%` nnz) e D4 (`Sparse7`: redução seletiva `49,8%`; AUROC UltraHard `1,0`), além de LCA `0,55–0,56` (batendo `Euc-FP32 d=64` `0,63`) e erro base de ancestralidade `4,4–5,7%`, mas refutou A4 (`Sparse7 d=32`: mAP `0,8882±0,0739`, dist `0,3353`). Causas: (i) `CSD-2` por coordenada + init $k_1=-2$ achatou ~26/32 coordenadas em $\alpha=0,125$–$0,25$ (~4 eixos efetivos), deformando ângulos; (ii) perda v4 com $\lambda_{\text{anc}}=1,0$, $\lambda_{\text{gromov}}=0,25$ e 60% de pares locais/ancestrais superotimizou LCA em detrimento de distorção/mAP, agravada por `weight_decay=0,01` também em escalas/expoentes (o controle `Static-v4` caiu de `0,89/0,25` para `0,75/0,29`).

## 2. Formulações

### 2.1 Núcleo `Sparse-CSD-Banach` + `Shift-Sat` ($K\in\{5,7\}$)

- Top-$K$ por linha (STE), tabela CSD determinística por `popcount`: $n=5\mapsto2^{-3}+2^{-4}=3/16$ ($L=15/16$); $n=7\mapsto2^{-3}=1/8$ ($L=7/8$); $m_i\in\{0,1,2,3\}$ (2 bits/linha); `Shift-Sat` ímpar 1-Lipschitz. $L_{\max}\le15/16$, $\rho\le31/32<1$, `MUL=0`.

### 2.2 Leitura `IsoCSD` Global (3 termos diádicos, 10 bits)

$$\alpha_{\text{iso}}=2^{k_1}+s_1\,2^{k_1-\delta_1}+s_2\,2^{k_1-\delta_2},\quad k_1\in\{-2,\dots,2\},\ \delta_1\in\{1,2\},\ \delta_2=\delta_1+2,\ s_1,s_2\in\{-1,0,1\},$$
$$y=\exp_0^c(\alpha_{\text{iso}} h_{t^*}).$$
- Escalar positivo ($\alpha_{\text{iso}}\ge\frac38 2^{k_1}>0$): preserva exatamente ângulos/cossenos em $\mathbb{R}^d$ (100% isotrópica).
- 3 bit-shifts + 2 add/sub por coordenada, `MUL=0`; 10 bits totais; resolução mínima $\approx6,25\%$.
- Init neutra $\alpha=1,0$ ($k_1=0,\delta_1=1,s_1=s_2=0$); contínua nos primeiros 250 passos, annealing QAT até 400, avaliação final dura.
- Memória $d=32$: `5702,16 bits = 0,6961 KB = 2,841%` de `Euc-FP32 d=64` (`<3,0%`); $d=16$: `2428,56 bits = 0,2965 KB`.

### 2.3 Perda e otimizador v5

- 400 passos; `AdamW lr=0,04`, warmup 20, cosseno até `0,005`, `grad_clip=2,0`, `quant_warmup=50`; `weight_decay=0` em escalas/expoentes/bias/leitura e `1e-4` apenas nas matrizes $W$.
- Batch 2048: **70% uniformes + 15% locais ($d\le2$) + 15% ancestrais**, estritamente treino (lote anc 512).
- $\lambda_{\text{dist}}=1,5$ (L1 relativa), $\lambda_{\text{anc}}=0,55$, $\lambda_{\text{gromov}}=0,12$, $\lambda_{\text{root}}=0,1$, $\lambda_{\text{eq}}=0,25$ (`stopgrad`), $\lambda_{\text{rad}}=0,15$ com casca $[0,70;0,96]$; multi-passo `0,35` ($R/2$) + `0,65` ($R$).
- Controle justo `Hyp-T3-Shift-Static-v5` em $d=32$ com exatamente a mesma perda/cronograma/amostragem.

## 3. Protocolo

- 192 treinos novos (2 modelos × 4 árvores × 2 dims × 4 curvaturas × 3 seeds) + 48 `Static-v5`.
- 60 pós-treinos em $c^*_J$: extrapolação $8\to32\to128$, parada adaptativa ($\tau_0=1,0$), zero-delta, OOD Padrão/Hard/UltraHard + risco-cobertura relacional, latência e ops.
- 4 gráficos comparando com `SparseBanach7 run_04`, `NL-Rad run_03`, `Banach run_02`, `Static-v5`, `Static run_02` e `Euc-FP32 d=64`.

## 4. Critérios Falsificáveis

| Critério | Validação | Refutação |
| --- | --- | --- |
| **A5** | `SparseBanach-IsoCSD` $d=32$ (`<3,0%` bits, `MUL=0`): mAP $\ge0,93$, std $\le0,06$, dist $\le0,22$, LCA $<0,70$, erro base $\le0,045$, Pareto $\ge$ `Static-v5` | Qualquer condição falha |
| **B5** | 24/24 por modelo novo: $\|h_{128}\|_\infty\le\Lambda$, $\hat\lambda<0$, queda mAP $\le0,02$ | Qualquer violação |
| **C5** | Economia $\ge30\%$, queda mAP $\le0,015$, ADDs/SUBs adaptativos competitivos com `Static`, raiz $<8$, zero-delta `0` ops | Nenhum $\varepsilon$ atinge |
| **D5** | AUROC `OOD-UltraHard` $\ge0,85$ **e** redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura | Qualquer condição falha |

Vereditos honestos em `conclusao_run05.md`.
