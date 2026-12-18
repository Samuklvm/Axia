# Hipótese Científica — `EXP-002 run_04`: `Shift-Sat` ímpar, `Sparse-CSD-Banach` (K=3/7), Leitura `CSD-2`, Gromov-LCA e `OOD-UltraHard`

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco` (`run_04`)
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md) (Adendo v4)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01/`, `run_02/`, `run_03/`
- **Seeds Fixas:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-17

## 1. Diagnóstico que motiva a rodada

A `run_03` confirmou B3 (Banach 16×) e C3 (economia 71–81%), mas refutou A3 (melhor `NL-Rad d=32`: mAP `0.9197`, distorção `0.2555`, LCA `1.223`, erro base de ancestralidade `0.1235`) e D3 (AUROC OOD Hard `1.0`, mas redução seletiva `28–33%` < `40%`). Causas: (i) núcleo Banach denso com $k_i\le-5$ tem ganho típico ~`0.14` (laço quase linear); (ii) `Shift-LeakyReLU` destrói ortantes negativos; (iii) expoente radial global salta de 2×; (iv) `lr=0.03` com decaimento imediato e quantização dura precoce gera colapso bimodal de seeds (`std(mAP)≈0.18–0.21`); (v) amostragem uniforme não alinha raio/Gromov à profundidade; (vi) OOD satura em `1.00` e o portão não combina resíduo dos dois nós nem novidade relacional.

## 2. Formulações

### 2.1 `Shift-Sat` (1-Lipschitz ímpar, `MUL=0`)

$$\sigma_{\text{sat}}(z)=\operatorname{clip}(z,-1,1)+2^{-2}\big(z-\operatorname{clip}(z,-1,1)\big).$$

Estritamente ímpar, preserva os $2^d$ ortantes, $\sup|\sigma'|=1$, `MUL=0` (`clip`, `sub`, `>>2`, `add`).

### 2.2 `Sparse-CSD-Banach` ($K\in\{3,7\}$)

- Máscara Top-$K$ por linha no núcleo ternário (STE através dos pesos zerados), $n_i=\operatorname{popcount}(\widehat W_i)\in\{0,\dots,K\}$.
- Escala CSD de 2 termos por tabela de `popcount`: $n=0\mapsto0$; $1\mapsto2^0-2^{-4}$; $2\mapsto2^{-1}-2^{-5}$; $3\mapsto2^{-2}+2^{-4}$; $4\mapsto2^{-2}-2^{-6}$; $5\mapsto2^{-3}+2^{-4}$; $6\mapsto2^{-3}+2^{-5}$; $7\mapsto2^{-3}$. $L_i=n_i\gamma\le15/16=0.9375$ ($n=7$: $0.875$), $\rho\le31/32<1$.
- Atenuação inteira aprendível por linha $m_i\in\{0,1,2,3\}$ (2 bits/linha): $\gamma_i=2^{-m_i}\gamma_{\text{banach}}(n_i)$ (subtrai $m_i$ dos dois expoentes), certificado preservado.

### 2.3 Laço e leitura `CSD-2`

- $\tilde x_0=\sigma_{\text{sat}}(\operatorname{HypT3Shift}_{\text{in}}(x))$, $h_0=\operatorname{clip}(\tilde x_0,-4,4)$.
- $u_t=\text{SparseCSDBanach}_{\text{core}}(\sigma_{\text{sat}}(h_{t-1}))+\tilde x_0+b_{\text{core}}$; $h_t=h_{t-1}+2^{-1}(\operatorname{clip}(u_t,-4,4)-h_{t-1})$.
- `CSD-2` por coordenada (7 bits/coord): $\alpha_j=2^{k_{1,j}}+s_j2^{k_{1,j}-\delta_{k,j}}$, $k_1\in\{-2,\dots,3\}$, $\delta_k\in\{1,2,3\}$, $s\in\{-1,0,+1\}$; $y=\exp_0^c(\alpha\odot h_{t^*})$; 2 shifts + 1 add/sub por coordenada, `MUL=0`.
- Memória em $d=32$: pesos $2048\times1.67=3420.16$ + biases $2048$ + `k_in` $160$ + `m_i` $64$ + `CSD-2` $224$ = **5916.16 bits = 0.7222 KB = 2.948%** de `Euc-FP32 d=64` (`<3.2%`, `MUL=0`).

### 2.4 Treino v4 e controle justo

- 400 passos, `AdamW` $lr=0.04$, warmup linear 25 passos, cosseno com piso `0.008`, `grad_clip_norm=2.0`.
- Warmup de quantização/esparsidade nos 60 primeiros passos (`smoothstep` de denso-Banach para `Sparse-CSD-Banach` Top-$K$ + STE); avaliação sempre dura (`MUL=0`, `popcount<=K`).
- Amostragem estratificada 2048 = 30% locais ($d_{\text{tree}}\le2$) + 30% ancestral-descendente + 40% uniformes, estritamente do split de treino (lote anc 512).
- $\lambda_{\text{anc}}=1.0$, $\lambda_{\text{root}}=0.1$, $\lambda_{\text{rad}}=0.15$ (hinge suave na média $\tilde r\in[0.65,0.95]$), $\lambda_{\text{eq}}=0.25$ (`stopgrad`), $\lambda_{\text{gromov}}=0.25$ com escala positiva aprendível livre $s_g$ alinhando $g(u,v)/s_g$ ao LCA verdadeiro e $r_c(n)/s_g$ à profundidade.
- **Controle justo:** `Hyp-T3-Shift-Static-v4` ($d=32$, 48 execuções) sob a mesma perda aplicável/cronograma, para isolar o ganho da arquitetura.

### 2.5 `OOD-UltraHard` e portão relacional

- Mantém OOD Padrão e OOD Hard da `run_03`; adiciona `ood_subtle_noise` ($\sigma=0.15\,\text{std}(x)$), `ood_chimera_interp` ($0.5x_a+0.5x_b$ entre subárvores distintas) e `ood_cross_tree` no agregado UltraHard.
- Portão relacional $\vdash$: incerteza do par = média de z-scores (calibração só ID) de (i) $4p(1-p)$ (inverso da margem de cone/ancestralidade), (ii) $\delta_R(u)+\delta_R(v)$ (energia residual do par), (iii) $\max(d_{\min}(u),d_{\min}(v))$ (novidade relacional). Risco-cobertura em 100/90/80/70% para ancestralidade e MAE LCA, redução em 80%.

## 3. Protocolo

- **192 treinos novos:** `Hyp-T3-SparseBanach3-Sat-CSD-R8`, `Hyp-T3-SparseBanach7-Sat-CSD-R8` × 4 árvores × 2 dims $\{16,32\}$ × 4 curvaturas × 3 seeds.
- **48 treinos de controle:** `Hyp-T3-Shift-Static-v4` em $d=32$ × 4 árvores × 4 curvaturas × 3 seeds.
- **60 pós-treinos em $c^*_J$:** 24 por modelo novo + 12 do controle (extrapolação $R=8\to32\to128$, parada adaptativa $\varepsilon\in\{0.01,0.03,0.05,0.10,0.15\}$, zero-delta, OOD Padrão/Hard/UltraHard + risco-cobertura, latência CPU 1 thread, auditoria de ops).
- **Baselines:** métricas de `run_02`/`run_03` carregadas; representantes `Euc-FP32-Static d=64`, `Hyp-T3-Shift-Static (run_02) d=32`, `Hyp-T3-Banach-R8 (run_02) d=32` e `Hyp-T3-Banach-NL-Rad-R8 (run_03) d=32` retreinados em `bal_b2_L8` seed 42 ($c^*_J$ de cada rodada) para OOD UltraHard, risco-cobertura relacional, latência e ops.

## 4. Critérios Falsificáveis

| Critério | Validação | Refutação |
| --- | --- | --- |
| **A4** | Em $d=32$ (`<3.2%` bits, `MUL=0`): mAP $\ge0.93$, $\operatorname{std}(\text{mAP})\le0.06$, distorção $\le0.22$, LCA $<0.95$, erro base anc. $\le0.05$ e Pareto $\ge$ `Static-v4` (mAP, distorção, ancestralidade, ops) | Qualquer condição falha |
| **B4** | 24/24 por modelo novo: $\|h_{128}\|_\infty\le\Lambda$, $\hat\lambda<0$, queda mAP $\le0.02$ | Qualquer violação |
| **C4** | Economia $\ge30\%$ com queda mAP $\le0.015$, forte corte de ADDs/SUBs ativos no núcleo ($K=3/7$), raiz $<8$ passos, `0` ops em zero-delta | Nenhum $\varepsilon$ atinge ou sem corte de ops |
| **D4** | AUROC `OOD-UltraHard` $\ge0.85$ (incluindo `ood_chimera_interp`) **e** redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura | Qualquer condição falha |

Vereditos honestos em `conclusao_run04.md`.
