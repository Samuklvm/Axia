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
| $\tilde{r}^*$ | $\tilde{r}^* = \sqrt{c^*}\, r_{\text{med}}$, raio euclidiano escalado pela curvatura ótima, sem o fator $\ln(b)$ de $\chi^*$ | Auditoria `run_01` ($d \le 16$, todas árvores): `Hyp-FP32` CV `7,19%` (`2,99%` balanceadas); `Hyp-T3-Lin` `32,21%`; `Hyp-T3-Trop` `30,69%`. `run_02` ($d \le 16$, todas): `Hyp-FP32` `7,19%`; `Hyp-T3-Shift` `29,67%`; `Hyp-T3-Shift-RMS` `51,53%`; `Hyp-T3-MaxBlock` `10,75%` | `2,46%`–`51,53%` ($d \le 16$); `2,46%`–`52,42%` todas as dimensões | `[42, 137, 2026]` | Intel Xeon CPU (8 workers) | `EXP-001` `run_01` / `run_02` | `em_teste` (confirmado para `Hyp-FP32` e `Hyp-T3-MaxBlock`; refutado para `Hyp-T3-Lin`, `Hyp-T3-Trop`, `Hyp-T3-Shift`, `Hyp-T3-Shift-RMS`) |
| $\rho_{\text{pack}}(\mathbb{T}_3)$ | Densidade física de empacotamento ternário (5 trits por byte: $3^5 = 243 \le 256$), resultando em $8/5 = 1{,}60$ bits/peso teóricos em byte fechado ou $1{,}67$ bpw conservador (3 trits/5 bits ou overhead de alinhamento), frente ao limite de Shannon $\log_2 3 \approx 1{,}58496$ bpw | $1{,}585$ bpw (teórico) / $1{,}67$ bpw (empacotado de referência) | $0\%$ (constante analítica) | N/A | Independente de hardware | Teoria $\mathbb{T}_3$ | `validado` |

---

## Notas Metodológicas

- Toda atualização desta tabela deve referenciar o ID do experimento e o diretório de rodada (ex.: `experimentos/EXP-001-tropical-ternario-hiperbolico/resultados/run_01/`).
- Invariantes `refutado`s **nunca são removidos**: permanecem documentados para impedir redescoberta redundante de becos sem saída teóricos.
