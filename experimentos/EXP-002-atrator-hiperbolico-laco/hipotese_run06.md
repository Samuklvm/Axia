# Hipótese Científica — `EXP-002 run_06`: `FWHT-16` + `Sparse-CSD-Banach` + `IsoCSD-16` + `CoordFreeze` + Perda v6

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco` (`run_06`)
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md) (Adendo v6)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01/`, `run_02/`, `run_03/`, `run_04/`, `run_05/`
- **Seeds Fixas:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-18

## 1. Diagnóstico que motiva a rodada

A `run_05` confirmou B5 (`48/48` em 16×) e a hipótese geométrica do `IsoCSD` global (distorção `0.2157<=0.22`, LCA `0.627<0.70`, `std(mAP)=0.0453<=0.06`, `2.841%` dos bits, `MUL=0`), mas refutou A5, C5 e D5: mAP `0.9120<0.93`, erro base de ancestralidade `15,40% >> 4,5%`, redução seletiva `12–14% << 45%` e ADDs/SUBs adaptativos `1665/1754 > Static-v5 1369`. A causa atribuída foi o rebalanceamento v5 (`λ_anc=0,55`, `λ_gromov=0,12`, 70% uniformes) e o custo do readout de 3 termos.

A `run_06` testa uma fusão mais barata e fisicamente ancorada: transformada de Walsh–Hadamard normalizada (`FWHT-16`, `MUL=0`, isometria $\ell_2$ exata) para mistura global sem custo de multiplicação, certificado de contração espectral $\ell_2$ via expoente inteiro $g_{\text{spec}}$, leitura isotrópica `IsoCSD-16` de **4 bits** (tabela fixa de 16 escalas CSD-2 exatas, máx. 2 shifts + 1 add/sub por coordenada), congelamento adaptativo de coordenadas (`CoordFreeze`), inferência Zero-Delta e perda v6 com **margem radial de ancestralidade**.

## 2. Formulações

### 2.1 `FWHT-16` normalizada e permutação fixa

- Em $d=32$: 2 blocos de 16; 4 estágios borboleta ($a+b$, $a-b$) + 1 bit-shift `>>2` por bloco; `MUL=0`; $\widehat H_{16}^\top \widehat H_{16}=I$ (isometria $\ell_2$ exata).
- Permutação fixa de intercalação (`interleave`/bit-swap) entre os dois blocos nos passos **pares** do laço: mistura global em 2 passos, custo zero de endereçamento.

### 2.2 Passo do atrator e certificado $\ell_2$

$$z = H_{\text{perm}}\big(\sigma_{\text{sat}}(h_{t-1})\big),\qquad u_t = 2^{-g_{\text{spec}}}\,\mathrm{Core}(z)+\tilde x_0+b_{\text{core}},$$
$$h_t = h_{t-1}+2^{-1}\big(\operatorname{clip}(u_t,-4,4)-h_{t-1}\big),$$
com $g_{\text{spec}}\ge0$ o menor inteiro tal que $2^{-g_{\text{spec}}}\|\Gamma \widehat W_{\text{core}}\|_2\le0{,}9375$; salvar no JSON `banach_sigma_max_l2`, `g_spec` e `banach_rho_l2` com $\rho_2\le\frac12(1+2^{-g_{\text{spec}}}\sigma_{\max})<1$.

### 2.3 Leitura `IsoCSD-16` (4 bits, `MUL=0`)

- Tabela fixa: $[0{,}1875; 0{,}25; 0{,}3125; 0{,}375; 0{,}4375; 0{,}5; 0{,}5625; 0{,}625; 0{,}75; 0{,}875; 1{,}0; 1{,}125; 1{,}25; 1{,}5; 1{,}75; 2{,}0]$.
- 4 bits totais, **máx. 2 bit-shifts + 1 add/sub por coordenada**, `MUL=0`, escala escalar $\alpha>0$ (isotropia exata).
- `alpha_soft` contínuo e positivo ($\alpha_{\text{soft}}>0$, init `1.0`, `weight_decay=0`, guarda de positividade `[0.05, 2.5]`); leitura contínua nos primeiros 250 passos e projeção STE para o valor mais próximo da tabela após o passo 250; avaliação final dura.

### 2.4 `CoordFreeze`, Zero-Delta e parada adaptativa

- Na inferência adaptativa ($t\ge2$), congela a coordenada $i$ se $|h_{t-1,i}-h_{t-2,i}|<\eta$, com $\eta\in\{0{,}01;0{,}03;0{,}05\}$ combinado a cada $\varepsilon\in\{0{,}01;0{,}03;0{,}05;0{,}10;0{,}15\}$; ao congelar, pula a linha $i$ do núcleo. Reportar fração congelada, ADDs/SUBs economizados e queda de mAP.
- Zero-Delta: cache por consulta com $\Delta x=0$ devolve `y` idêntico com `0` passos e `0` ops de núcleo.

### 2.5 Perda v6 e otimizador

- 400 passos; `AdamW lr=0,04`, warmup 20, cosseno até `lr_min=0,005`, `grad_clip=2,0`, `quant_warmup=50`; `weight_decay=1e-4` apenas nas matrizes $W$.
- Batch `2048` = **60% uniformes + 20% locais ($d_T\le2$) + 20% ancestrais**, estritamente treino (lote de ancestralidade 512).
- $\lambda_{\text{dist}}=1{,}15$, $\lambda_{\text{anc}}=0{,}90$, $\lambda_{\text{rad\_anc}}=0{,}25$ com $\operatorname{ReLU}(m_{\text{rad}}-(r_{\text{hyp}}(\text{filho})-r_{\text{hyp}}(\text{pai})))$ e $m_{\text{rad}}=0{,}10$ (valor operacional adotado e documentado no Adendo v6), $\lambda_{\text{gromov}}=0{,}15$, $\lambda_{\text{root}}=0{,}1$, $\lambda_{\text{eq}}=0{,}25$, $\lambda_{\text{rad}}=0{,}15$ (casca $[0{,}70;0{,}96]$); multi-passo `0,35` ($R/2$) + `0,65` ($R$).
- Controle justo `Hyp-T3-Shift-Static-v6` em $d=32$ sob a mesma perda/cronograma/amostragem (sem laço/`L_eq`/warmup de esparsidade/leitura quantizada).

## 3. Protocolo

- **Grade focada em $d=32$:** 2 modelos novos (`Hyp-T3-FWHT-SparseBanach5-Iso16-R8`, `Hyp-T3-FWHT-SparseBanach7-Iso16-R8`) + controle `Hyp-T3-Shift-Static-v6` × 4 árvores (`bal_b2_L8`, `bal_b3_L6`, `bal_b4_L5`, `irregular_n600`) × 1 dim (`32`) × 4 curvaturas (`0.05, 0.1, 0.25, 0.5`) × 3 seeds = **144 treinos**.
- **Pós-treino completo em $c^*_J$:** 36 execuções (2 novos + controle, 4 árvores × 3 seeds): extrapolação $R=8\to32\to128$ (16×), parada adaptativa com e sem `CoordFreeze` e contagem efetiva de ADDs/SUBs, Zero-Delta, `OOD Padrão` + `OOD Hard` + `OOD-UltraHard` + risco-cobertura relacional, latência CPU 1 thread.

## 4. Critérios Falsificáveis (Portão 1 — 4/4)

| Critério | Validação | Refutação |
| --- | --- | --- |
| **A6** | Modelo novo $d=32$ (`<3,0%` bits, `MUL=0`): mAP $\ge0{,}92$ (std $\le0{,}06$), distorção $\le0{,}22$, MAE LCA $\le0{,}65$, erro base de ancestralidade $\le0{,}05$ | Qualquer condição falha em ambos os modelos novos |
| **B6** | 24/24 por modelo novo em $R=8\to32$ e $R=8\to128$: $\|h_t\|_\infty\le\Lambda$, $\hat\lambda<0$, queda de mAP $\le0{,}02$ | Qualquer violação |
| **C6** | Economia $\ge30\%$ com queda de mAP $\le0{,}015$, raiz $<8$ passos, `0` ops em zero-delta e ADDs/SUBs adaptativos (com ou sem `CoordFreeze`) competitivos com `Static-v6` | Nenhuma configuração atinge |
| **D6** | AUROC `OOD-UltraHard` $\ge0{,}85$ **e** redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura seletiva | Qualquer condição falha |

Vereditos honestos em `conclusao_run06.md` com os números reais de `resultados/run_06/`.
