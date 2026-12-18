# Hipótese Científica — `EXP-002 run_07`: Atrator Autônomo no Tempo + `IsoCSD-16` v7 + `CoordFreeze`

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco` (`run_07`)
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md) (Adendo v7 — Teorema da Invariância Temporal do Atrator)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01/` … `run_06/`, `EXP-002b/resultados/run_01/`, `EXP-002c/resultados/run_01/`
- **Seeds Fixas:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-18

## 1. Diagnóstico que motiva a rodada

A `run_06` provou que alternar a permutação da `FWHT-16` entre passos pares e ímpares ($\widehat H_{\text{par}}\ne\widehat H_{\text{ímpar}}$) transforma o atrator em um **ciclo limite de período 2**: $\|\Delta h_t\|_1$ estagna em `~1.0` até $t=128$ em vez de decair para `10^-8`; $\mathcal L_{\text{eq}}$ reage esmagando `alpha` para `0.1875–0.25` e o raio, colapsando `dist=0.45–0.46` e `mAP=0.85–0.86`; além disso `FWHT-16` forçou `g_spec=1` (corte de 50% do núcleo) e somou `+1.024` ADDs/SUBs em $R=8$. O que venceu e permanece: `IsoCSD-16` (`4 bits`, `0.695 KB`, `2.84%` bits, `MUL=0`), `CoordFreeze` (congelou até `31%` das coordenadas sem perda de mAP), `OOD-UltraHard=1.00` e a margem radial de ancestralidade (que levou `Static-v6` a `0.030` de erro base e `red80=76%`).

## 2. Formulações

### 2.1 Arquitetura campeã limpa (`Hyp-T3-SparseBanach{5,7}-Iso16-R8`)

- **Sem `FWHT-16` e sem `g_spec`:** retorno ao motor autônomo em $\ell_\infty$ da `run_05`; $h_t=F(h_{t-1})$ é estritamente invariante no tempo; contração certificada por `popcount + CSD` ($L_i\le15/16<1$, $\rho\le31/32$); decaimento exponencial real até $\|\Delta h_{128}\|_1<10^{-6}$ e `~1.024` somas menos que a `run_06`.
- **Tabela `IsoCSD-16` v7 (4 bits):** $\mathcal T_{16}^{v7}=[0.25,0.28125,0.3125,0.34375,0.375,0.40625,0.4375,0.5,0.5625,0.625,0.75,0.875,1.0,1.125,1.25,1.5]$, todos os valores representáveis em CSD-2/3 exato (`MUL=0`, máx. 3 shifts + 2 add/sub por coordenada; 3/16 com 1 termo, 11/16 com 2 termos, 2/16 com 3 termos). `alpha_soft` positivo init `0.50` (`wd=0`), parametrizado suavemente em CSD-3 positivo com projeção STE para o valor mais próximo da tabela após o passo 250.
- **`CoordFreeze` no ponto fixo real:** na inferência adaptativa ($t\ge2$), congela a coordenada $i$ se $|h_{t-1,i}-h_{t-2,i}|<\eta$ ($\eta\in\{0.01,0.03,0.05\}$), pulando a linha $i$ do núcleo. Zero-Delta devolve `y` idêntico do cache com `0` passos e `0` ops.

### 2.2 Perda v7 e otimizador

- 400 passos; `AdamW lr=0.04`, warmup 20, cosseno até `0.005`, `grad_clip=2.0`, `quant_warmup=50`, `readout_quant_start=250`; `weight_decay=1e-4` só em $W$ (`0` em escalas/bias/leitura).
- Batch `2048` = **65% uniformes + 15% locais ($d_T\le2$) + 20% ancestrais**, estritamente treino (lote anc 512, lote de arestas pai-filho diretas 256).
- $\lambda_{\text{dist}}=1.35$, $\lambda_{\text{anc}}=0.85$, $\lambda_{\text{rad\_anc}}=0.25$ com $m_{\text{rad}}=0.12$ em $\operatorname{ReLU}(m_{\text{rad}}-(r_{\text{hyp}}(\text{filho})-r_{\text{hyp}}(\text{pai})))$ sobre arestas diretas de treino, $\lambda_{\text{gromov}}=0.12$, $\lambda_{\text{root}}=0.1$, $\lambda_{\text{eq}}=0.25$ (`stopgrad`), $\lambda_{\text{rad}}=0.15$ com casca $0.72\le\tilde r\le0.96$; multi-passo `0.35` ($R/2$) + `0.65` ($R$).
- Controle justo `Hyp-T3-Shift-Static-v7` ($d=32$) sob a mesma perda/cronograma/amostragem aplicável.

## 3. Protocolo

- **Grade:** 3 modelos (`SparseBanach5-Iso16`, `SparseBanach7-Iso16`, `Static-v7`) × 4 árvores (`bal_b2_L8`, `bal_b3_L6`, `bal_b4_L5`, `irregular_n600`) × 1 dim (`d=32`) × 4 curvaturas (`0.05, 0.1, 0.25, 0.5`) × 3 seeds = **144 treinos** + **36 pós-treinos** em $c^*_J$ (extrapolação `16×` $R=8\to128$, parada $\Delta$ + `CoordFreeze`, Zero-Delta, `OOD-UltraHard` + risco-cobertura relacional, latência CPU 1 thread).
- **Testes obrigatórios:** $\|\Delta h_{128}\|_1<10^{-6}$ (fim do ciclo de período 2), `0 NaN`, `MUL=0`, `bits_pct<3.0%`, `IsoCSD-16 v7` estritamente isotrópico e 4 bits.

## 4. Critérios Falsificáveis (Portão 1 — 4/4)

| Critério | Validação | Refutação |
| --- | --- | --- |
| **A7** | Modelo novo $d=32$ (`<3%` bits, `MUL=0`): mAP $\ge0.91$ (std $\le0.06$), distorção $\le0.23$, MAE LCA $\le0.65$, erro base de ancestralidade $\le0.05$ | Qualquer condição falha em ambos os modelos novos |
| **B7** | 12/12 por modelo novo (24/24 total) em $R=8\to32$ e $R=8\to128$: $\|h_t\|_\infty\le\Lambda$, $\hat\lambda<0$, queda mAP $\le0.02$ e $\|\Delta h_{128}\|_1<10^{-6}$ | Qualquer violação |
| **C7** | Economia $\ge30\%$ com queda mAP $\le0.015$, raiz $<8$, `0` ops em zero-delta e ADDs/SUBs adaptativos + `CoordFreeze` competitivos ou menores que `Static-v7` | Nenhuma configuração atinge |
| **D7** | AUROC `OOD-UltraHard` $\ge0.85$ **e** redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura seletiva | Qualquer condição falha |

Vereditos honestos em `conclusao_run07.md` com os números reais de `resultados/run_07/`.
