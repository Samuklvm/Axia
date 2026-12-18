# Hipótese Científica — `EXP-002 run_03`: `Hyp-T3-Banach-NL` (Shift-LeakyReLU), Equilíbrio Invariante a Escala e OOD Hard

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco` (`run_03`)
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md) (Adendo v3)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01/`, `EXP-002/resultados/run_02/`
- **Seeds Fixas:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-17

## 1. Diagnóstico que motiva a rodada

A `run_02` validou B2 (extrapolação 16×) e C2 (parada corrigida), mas falhou em A2 (distorção `0.36–0.38` vs. alvo `≤0.22`; MAE LCA `1.28`) e D (erro base de ancestralidade `~0.12`, redução seletiva `26.7–30.9%`). Causas: **Colapso Afim** (laço sem não-linearidade interna; `clip` inativo com `||h||∞≈1.55<4`) e **Encolhimento Radial** (penalidade `L_eq` homogênea não normalizada).

## 2. Formulações

### 2.1 `Hyp-T3-Banach-NL` (`MUL=0`, iso-memória exata `0.3011/0.7066 KB`)

- `Shift-LeakyReLU`: $\sigma_{\text{shift}}(z)=\max(z,2^{-2}z)$ (1 comparação + 1 bit-shift; Lipschitz exatamente 1).
- $h_0=\operatorname{clip}(\operatorname{HypT3Shift}_{\text{in}}(x),-\Lambda,\Lambda)$;
  $u_t=\operatorname{HypT3Shift}_{\text{core}}^{\text{Banach}}(\sigma_{\text{shift}}(h_{t-1}))+h_0$;
  $h_t=h_{t-1}+2^{-1}(\operatorname{clip}(u_t,-\Lambda,\Lambda)-h_{t-1})$; $y=\exp_0^c(h_R)$.
- Contração $\rho\le(1+L_{\max})/2<1$ preservada pelo Teorema de Banach até $R=128$.

### 2.2 `Hyp-T3-Banach-NL-Rad` (`MUL=0`, `+5 bits` → `0.7072 KB` em `d=32`)

- Mesmo núcleo; saída $y=\exp_0^c(2^{k_{\text{out}}}h_R)$, $k_{\text{out}}\in\{-2,-1,0,1,2\}$ (expoente global aprendível; opção por coordenada implementada, `+5·d` bits). No treino usa-se relaxação contínua $2^{s_{\text{out}}}h$ (gradiente estável); na inferência dura `ldexp` inteiro.

### 2.3 Perda

- $\mathcal L_{\text{eq}}=\operatorname{mean}_n\!\big[\|h_{R,n}-h_{R-1,n}\|_1/(\operatorname{stopgrad}(\|h_{R,n}\|_1)+1)\big]$ (invariante a escala).
- $\mathcal L_{\text{geom}}(h)=\text{distorção}+\lambda_{\text{anc}}\text{BCE}_{\text{anc}}+\lambda_{\text{root}}R(\text{raiz})^2+\lambda_{\text{rad}}[\text{ReLU}(0.65-\tilde r)^2+\text{ReLU}(\tilde r-0.95)^2]$, com $\tilde r=\sqrt c\,r_{\text{med}}$ (média do lote), $\lambda_{\text{anc}}=0.5$, $\lambda_{\text{root}}=0.1$, $\lambda_{\text{rad}}=0.2$.
- $\mathcal L_{\text{total}}=0.35\,\mathcal L_{\text{geom}}(h_{R/2})+0.65\,\mathcal L_{\text{geom}}(h_R)+\lambda_{\text{eq}}\mathcal L_{\text{eq}}$, $\lambda_{\text{eq}}=0.25$; 300 passos, Adam $lr=0.03$, cosseno, lotes 2048/512, $s_{\text{out}}$ init `1.0`.

### 2.4 OOD Hard

- 3 estresses originais (`ood_noise`, `ood_perm`, `ood_contradict`) + `ood_near_manifold` ($\sigma\in[0.25,0.50]\operatorname{std}(X)$) + `ood_cross_tree` (features de outra árvore).
- Portão $\vdash$: Platt no treino, média de z-scores (resíduo/convergência, distância ao protótipo, margem de cone). AUROC OOD Padrão vs. OOD Hard; risco-cobertura em 100/90/80/70% e redução em 80%.

## 3. Protocolo

- **288 treinos:** `Hyp-T3-Banach-NL-R4`, `Hyp-T3-Banach-NL-R8`, `Hyp-T3-Banach-NL-Rad-R8` × 4 árvores × 2 dims $\{16,32\}$ × 4 curvaturas $\{0.05,0.1,0.25,0.5\}$ × 3 seeds.
- **Baselines:** métricas da `run_02` carregadas (`Euc-FP32-Static d=64`, `Hyp-T3-Shift-Static`, `Hyp-T3-Banach-R8`); representantes `Euc-FP32-Static d=64`, `Hyp-T3-Shift-Static d=32` e `Hyp-T3-Banach-R8 (run_02)` d=32 retreinados deterministicamente em `bal_b2_L8` seed 42 (`c*_J` da `run_02`) para o benchmark OOD Hard e latência.
- **48 pós-treinos:** 24 `Hyp-T3-Banach-NL-R8` + 24 `Hyp-T3-Banach-NL-Rad-R8` em $c^*_J$: extrapolação $R=8\to32\to128$, parada corrigida ($\varepsilon\in\{0.01,0.03,0.05,0.10,0.15\}$, $\tau_0=1.0$), zero-delta, OOD Hard + OOD original + risco-cobertura, latência CPU 1 thread.

## 4. Critérios Falsificáveis

| Critério | Validação | Refutação |
| --- | --- | --- |
| **A3** | `NL` ou `NL-Rad` em $d=32$ (`<3%` bits, `MUL=0`): mAP $\ge0.92$, distorção $\le0.22$, MAE LCA $<1.00$, erro base de ancestralidade $\le0.04$ | Qualquer condição falha |
| **B3** | 24/24 execuções com $\|h_{128}\|_\infty\le\Lambda$, $\hat\lambda<0$, queda média de mAP $\le0.02$ | Qualquer violação |
| **C3** | Economia $\ge30\%$ com queda de mAP $\le0.015$, raiz sem bug, `0` ops em zero-delta | Nenhum $\varepsilon$ atinge |
| **D3** | AUROC OOD Hard $\ge0.85$ **e** redução de erro de ancestralidade $\ge40\%$ em 80% de cobertura | Qualquer condição falha |

Vereditos honestos em `conclusao_run03.md`.
