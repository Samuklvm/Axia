# Constantes Críticas e Invariantes Empíricos — Axia

Tabela viva de constantes matemáticas, regimes ótimos e candidatos a invariantes adimensionais investigados ao longo dos experimentos da Axia.

**Legenda de Status:**
- `hipótese` — Definido teoricamente, ainda não medido.
- `em_teste` — Medições preliminares em curso ou cobertura parcial da grade.
- `validado` — Confirmado sob critérios falsificáveis pré-estabelecidos em múltiplas seeds e configurações.
- `refutado` — Falhou no critério falsificável (mantido no registro com diagnóstico).

---

## Registro de Constantes e Invariantes

| Símbolo | Definição Matemática | Faixa Medida | Desvio Relativo (CV) | Seeds | Hardware | Origem | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| $c^*$ | Curvatura negativa ótima ($\kappa = -c^*$) que minimiza distorção / maximiza mAP na Bola de Poincaré $\mathbb{B}_c^d$ | *Pendente (`EXP-001`)* | *Pendente* | `[42, 137, 2026]` | Intel Xeon 4-core CPU (15 GB RAM) | `EXP-001` | `hipótese` |
| $\chi^*$ | $\chi^* = \dfrac{\sqrt{c^*}\, r_{\text{med}}}{\ln(b)}$, candidato a invariante adimensional relacionando curvatura ótima, raio euclidiano médio $r_{\text{med}}$ na bola e fator de ramificação $b$ | Medido em `run_01` ($d \le 16$, todas árvores): `Hyp-FP32` $\mu=0.9515$ (CV `26,51%`); `Hyp-T3-Lin` $\mu=0.3995$ (CV `50,85%`); `Hyp-T3-Trop` $\mu=0.6931$ (CV `42,99%`) | `26,51%`–`50,85%` ($d \le 16$); `26,77%`–`69,69%` em todas as dimensões | `[42, 137, 2026]` | Intel Xeon CPU (execução paralela 8 workers) | `EXP-001` `run_01` | `refutado` |
| $R_{\text{hyp}}^*$ | $R_{\text{hyp}} = \dfrac{2}{\sqrt{c^*}}\operatorname{artanh}\!\left(\sqrt{c^*}\, r_{\text{med}}\right)$, raio hiperbólico geodésico médio na curvatura ótima $c^*$ | Medido em `run_01` (auditoria `run_02`): $\sqrt{c^*}R_{\text{hyp}}$ tem CV `27,43%` (`Hyp-FP32`), `36,63%` (`Hyp-T3-Lin`) e `44,62%` (`Hyp-T3-Trop`) em $d \le 16$ | `27,43%`–`44,62%` ($d \le 16$); até `136,85%` em todas as dimensões | `[42, 137, 2026]` | Intel Xeon CPU (8 workers) | `EXP-001` `run_01` / auditoria `run_02` | `refutado` |
| $\tilde{r}^*$ | $\tilde{r}^* = \sqrt{c^*}\, r_{\text{med}}$, raio euclidiano escalado pela curvatura ótima, sem o fator $\ln(b)$ de $\chi^*$ | Auditoria `run_01` ($d \le 16$, todas árvores): `Hyp-FP32` CV `7,19%` (`2,99%` balanceadas); `Hyp-T3-Lin` `32,21%`; `Hyp-T3-Trop` `30,69%`. `run_02` ($d \le 16$, todas): `Hyp-FP32` `7,19%`; `Hyp-T3-Shift` `29,67%`; `Hyp-T3-Shift-RMS` `51,53%`; `Hyp-T3-MaxBlock` `10,75%`. `EXP-002` `run_01` (selecionados em $c^*_J$, 4 árvores × 3 seeds): `Hyp-T3-Shift-Static` CV `3,15%` ($d=16$) e `15,16%` ($d=32$; `1,65%` nas balanceadas); `Hyp-T3-Loop-R2/R4/R8` CV `13,80%`–`28,05%` (todas as árvores) e `6,07%`–`29,72%` (balanceadas) | `2,46%`–`51,53%` (`EXP-001`, $d \le 16$); `2,46%`–`52,42%` (`EXP-001`, todas as dimensões); `3,15%`–`28,05%` (`EXP-002`, todas as árvores); `1,65%`–`29,72%` (`EXP-002`, balanceadas) | `[42, 137, 2026]` | Intel Xeon CPU (8 workers) / CPU AMD64 12 núcleos (8 workers) | `EXP-001` `run_01`/`run_02`; `EXP-002` `run_01` | `em_teste` (confirmado para `Hyp-FP32` e `Hyp-T3-MaxBlock`; refutado para `Hyp-T3-Lin`, `Hyp-T3-Trop`, `Hyp-T3-Shift`, `Hyp-T3-Shift-RMS`; `EXP-002`: confirmado para `Hyp-T3-Shift-Static d=16` e regimes balanceados $d=32$, misto para os laços e `Static d=32` com `irregular_n600`, refutado como invariante universal) |
| $\hat\lambda$ | Expoente de Lyapunov empírico da trajetória de estados, $\hat\lambda = \frac{1}{T-1}\sum_{t=2}^{T}\ln\!\left(\frac{\|\Delta h_t\|_1+10^{-9}}{\|\Delta h_{t-1}\|_1+10^{-9}}\right)$, com $\Delta h_t = h_t - h_{t-1}$ | `EXP-002` `run_01` (extrapolação $R=8\to32$, `Hyp-T3-Loop-R8` selecionado, 24 execuções): média `-0,0478` (desvio `0,0365`); faixa `[-0,1377, +0,0092]`; negativo em `23/24` (`11/12` em $d=16$, `12/12` em $d=32$; $d=32$ balanceado: faixa `[-0,1053, -0,0444]`, média `-0,0654`). Taxa de contração média $\rho_t \approx 0,90$–`0,96` ($<1$), mas $\|h_t\|_\infty$ cresce (média `0,96` em $t=2$ para `2,67` em $t=32$; máximo `3,9988` $\le \Lambda=4$) e a queda média de mAP é `0,1256 ± 0,1927` | n/a (grandeza com sinal; desvio `0,0365`) | `[42, 137, 2026]` | CPU AMD64 12 núcleos (Windows 11, 8 workers) | `EXP-002` `run_01` | `refutado` (Critério B: $\hat\lambda<0$ em 23/24 e limite de norma em 24/24, porém a queda de mAP em 4× excede `0,02`: média `0,1256`; não há atrator universal que preserve mAP) |
| $\rho_{\text{pack}}(\mathbb{T}_3)$ | Densidade física de empacotamento ternário (5 trits por byte: $3^5 = 243 \le 256$), resultando em $8/5 = 1{,}60$ bits/peso teóricos em byte fechado ou $1{,}67$ bpw conservador (3 trits/5 bits ou overhead de alinhamento), frente ao limite de Shannon $\log_2 3 \approx 1{,}58496$ bpw | $1{,}585$ bpw (teórico) / $1{,}67$ bpw (empacotado de referência) | $0\%$ (constante analítica) | N/A | Independente de hardware | Teoria $\mathbb{T}_3$ | `validado` |

---

## Notas Metodológicas

- Toda atualização desta tabela deve referenciar o ID do experimento e o diretório de rodada (ex.: `experimentos/EXP-001-tropical-ternario-hiperbolico/resultados/run_01/`).
- Invariantes `refutado`s **nunca são removidos**: permanecem documentados para impedir redescoberta redundante de becos sem saída teóricos.
- **Atualização `EXP-002` `run_01` (2026-12-17):** faixa medida de $\hat\lambda$ em extrapolação 4× registrada na tabela; $\tilde{r}^*$ permanece `em_teste` (estável em `Hyp-T3-Shift-Static d=16` e em regimes balanceados $d=32$ sob a perda com saturação suave, mas com CV de até `28,05%` nos laços e `15,16%` no `Static d=32` com `irregular_n600`). Referência: `experimentos/EXP-002-atrator-hiperbolico-laco/resultados/run_01/resultado_exp002_run_01.json`.
