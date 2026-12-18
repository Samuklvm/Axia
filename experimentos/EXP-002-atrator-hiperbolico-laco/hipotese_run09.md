# Hipótese Científica — `EXP-002 run_09`: Readout Anisotrópico `AnisoCSD2-16` / `AnisoShift-8` para Fechar o Portão 1 (4/4)

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco` (`run_09`)
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md) (Adendo v9 — Readout Anisotrópico CSD-2 Unimodular de Baixo Custo)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..08/`, `EXP-002b/resultados/run_01..03/`, `EXP-002c/resultados/run_01..03/`
- **Seeds Fixas:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-18

## 1. Diagnóstico que motiva a rodada

A `run_08` confirmou **B8 `36/36`** e fechou `mAP` (`SB5-Dual10 = 0.9521 ± 0.0346`, `std ≤ 0.039` nos 3 modelos) e `root_max` (`1–3` passos em $\varepsilon=0.10$, `1` em $\varepsilon=0.15$), mas refutou A8/C8/D8. A autópsia cruzada de `run_04`, `run_05`, `run_07`, `run_08` e `EXP-002b run_03` isolou a causa: a leitura **isotrópica** (`IsoCSD-16`, um único $\alpha$ global) asfixiou os cones de ancestralidade e as ASTs. Quando a leitura tinha escala independente por coordenada (`run_04`: $\alpha_i\in[0.125,1.5]$; `Static-v8`/`Static-v9`: bit-shifts independentes por coordenada), `base_anc <= 0.044`, `red80 >= 49.8%` e as ASTs subiam fortemente. O `Iso16` único multiplicou o erro de ancestralidade por ~2–3 (`0.113–0.131` na `run_08`) e ainda custou `64` ADDs no pior caso (causando a perda de `1.16` ADD no C8).

## 2. Formulações v9

### 2.1 `AnisoCSD2-16` (4 bits/coord = 128 bits em $d=32$; $\le 2$ termos CSD, no máximo 1 ADD/SUB por coordenada)

Tabela exata (16 escalas em `[0.125, 1.5]`, todas com $\le 2$ termos CSD; erro relativo máximo de quantização `11.11%`):
$$\mathcal T_{16}^{\text{aniso}}=[0.125, 0.15625, 0.1875, 0.21875, 0.25, 0.3125, 0.375, 0.4375, 0.5, 0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.5].$$
Termos CSD-2 exatos: $0.125=2^{-3}$, $0.15625=2^{-3}+2^{-5}$, $0.1875=2^{-3}+2^{-4}$, $0.21875=2^{-2}-2^{-5}$, $0.25=2^{-2}$, $0.3125=2^{-2}+2^{-4}$, $0.375=2^{-1}-2^{-3}$, $0.4375=2^{-1}-2^{-4}$, $0.5=2^{-1}$, $0.625=2^{-1}+2^{-3}$, $0.75=2^{-1}+2^{-2}$, $0.875=2^{0}-2^{-3}$, $1.0=2^{0}$, $1.125=2^{0}+2^{-3}$, $1.25=2^{0}+2^{-2}$, $1.5=2^{0}+2^{-1}$. São 4/16 potências puras (`0` ADDs) e 12/16 com 1 ADD; custo médio `24` ADDs (máximo `32`, metade dos `64` do CSD-3 v7).

Parametrização unimodular por coordenada (1 escalar livre $u_i$ por dimensão, `wd=0`):
$$\alpha_{i,\text{soft}}=0.125+1.375\,\sigma(u_i)\in(0.125,1.5),\qquad \alpha_{i,\text{soft}}(u_i^{(0)})=0.50.$$
Após `quant_warmup_steps = 80`, a leitura usa STE para o elemento mais próximo de $\mathcal T_{16}^{\text{aniso}}$:
$$\alpha_{i,\text{STE}}=\alpha_{i,\text{soft}}+\operatorname{stopgrad}(\alpha_{i,k^*}-\alpha_{i,\text{soft}}),\qquad k^*=\arg\min_k|\alpha_{i,\text{soft}}-\mathcal T_{16}^{\text{aniso}}[k]|.$$
A inferência dura usa `ldexp` por coordenada com $\le 2$ termos CSD exatos (`MUL=0`): $y_i^{(s)}=\alpha_{i,k^*}h_i$. Memória total em $d=32$: `5852.16 bits = 0.714375 KB = 2.9158%` de `Euc-FP32 d=64` (`<3.0%`), com `fixed_adds = nnz_in + 128` (`448` em `SB5-Dual10`, `512` em `SB5-Dual12`/`SB7-Dual12`) e `adds_subs_R8 = 3520 / 3584 / 4096`.

### 2.2 `AnisoShift-8` (3 bits/coord = 96 bits em $d=32$; 0 ADDs no readout)

Potências de 2 puras por coordenada: $\mathcal T^{\text{shift}}=[0.125, 0.25, 0.5, 1.0, 2.0]=[2^{-3},2^{-2},2^{-1},2^{0},2^{1}]$ (5 níveis utilizados codificados em 3 bits/coord; nome de protocolo `AnisoShift-8`). Parametrização $\alpha_{i,\text{soft}}=0.125+1.875\,\sigma(u_i)$, init `0.50`, `wd=0`, STE após passo `80` para o nível mais próximo; inferência dura `y_i = ldexp(h_i, e_i)` com **0 ADDs/SUBs** no readout. Memória: `5820.16 bits = 0.710469 KB = 2.8999%`; `fixed_adds = nnz_in + 96 = 480` em `SB5-Dual12`; `adds_subs_R8 = 3552`.

### 2.3 Núcleo, treino e perda v9

- **Núcleo inalterado da `run_08`:** `DualSparse` `W_in` Top-$K_{\text{in}}$ (`10/12`) + `W_core` Top-$K_{\text{core}}$ (`5/7`), `Shift-Sat`, amortecimento diádico `p_i∈{1,2}` (STE forward `p_hard`, 32 bits, `MUL=0`), parada `tau0=4.0`, equilíbrio extra na raiz `0.05*||h_1(root)-h_0(root)||_1`.
- **Treino:** `600` passos, `AdamW lr=0.04`, warmup `30`, cosseno até `0.002`, `grad_clip=2.0`, `quant_warmup_steps=80`, `wd=1e-4` só em `W` (`0` em $u_i$, bias, $k_{\text{in}}$, $p_i$).
- **Batch:** `2048` = 65% uniformes + 15% locais ($d_T\le2$) + 20% ancestrais; `batch_anc_pairs=768`, `batch_edge_pairs=256`.
- **Perda v9:** $\lambda_{\text{dist}}=1.65$, $\lambda_{\text{anc}}=1.15$, $\lambda_{\text{rad\_anc}}=0.18$ ($m_{\text{rad}}=0.10$ em arestas diretas de treino), $\lambda_{\text{gromov}}=0.22$, $\lambda_{\text{root}}=0.12$, $\lambda_{\text{rad}}=0.15$ (casca $0.72\le\tilde r\le0.96$), $\lambda_{\text{eq}}=0.25$ (`stopgrad`) + `0.05*||h1(root)-h0(root)||_1`, multi-passo `0.35` ($R/2$) + `0.65` ($R$).

## 3. Grade e auditoria estatística

- **Modelos:** `Hyp-T3-SB5-Dual10-AnisoCSD2-R8`, `Hyp-T3-SB5-Dual12-AnisoShift-R8`, `Hyp-T3-SB7-Dual12-AnisoCSD2-R8` + controle `Hyp-T3-Shift-Static-v9` ($d=32$).
- **Grade:** 4 modelos × 4 árvores (`bal_b2_L8`, `bal_b3_L6`, `bal_b4_L5`, `irregular_n600`) × 4 curvaturas (`0.05, 0.1, 0.25, 0.5`) × 3 seeds = **192 treinos** + **48 pós-treinos** em $c^*_J$.
- **Auditoria estatística:** IC95% por bootstrap com `10.000` amostras para mAP, distorção, LCA, AUC e $\tilde r$; teste de Wilcoxon pareado (`n=12` pares árvore×seed) contra `Static-v9` e `Euc-FP32 d=64` (baseline histórico da `run_02`); análise formal de $\tilde r$ (média, desvio, CV, fração na casca) e $\hat\lambda$ (média, desvio, negativos, $\Delta h_{128}$).

## 4. Critérios Falsificáveis (`Portão 1 — 4/4`)

| Critério | Validação | Refutação |
| --- | --- | --- |
| **A9** | Modelo novo em $d=32$ (`<3.0%` bits, `MUL=0`): mAP $\ge0.91$ (std $\le0.06$), distorção $\le0.23$, MAE LCA $\le0.65$, erro base de ancestralidade $\le0.05$ | Nenhum modelo fecha todas |
| **B9** | 100% de convergência 16× por modelo novo: `||Δh_128||_1 < 1e-6`, `||h_t||_∞ ≤ 4.0`, `λ̂ < 0`, queda mAP $\le0.02$ | Qualquer violação |
| **C9** | Economia $\ge30\%$ com queda mAP $\le0.015$, `0` ops Zero-Delta, `root_max < 8.0` e ADDs/SUBs adaptativos + `CoordFreeze` **estritamente $\le$ `Static-v9`** | Nenhuma configuração atinge |
| **D9** | AUROC `OOD-UltraHard ≥ 0.85` **e** redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura | Qualquer condição falha |

Vereditos honestos em `conclusao_run09.md` com os números reais de `resultados/run_09/`.
