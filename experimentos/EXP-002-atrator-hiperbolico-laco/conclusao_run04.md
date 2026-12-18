# Conclusão — `EXP-002` `run_04`: `Shift-Sat` ímpar, `Sparse-CSD-Banach` (K=3/7), Leitura `CSD-2`, Gromov-LCA e `OOD-UltraHard`

- **Rodada:** `resultados/run_04/`
- **Data de Execução:** 2026-12-17
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **16/16 aprovados** (12 anteriores + 4 novos obrigatórios): `Shift-Sat` estritamente ímpar, 1-Lipschitz exata e `MUL=0`; `Sparse-CSD-Banach` K=3/7 com `popcount<=K`, $L_i\le15/16<1$, contração estrita até $R=128$ em FP64, `0 NaN` e `MUL=0`; `CSD-2` com exatamente 2 shifts + 1 add/sub por coordenada e auditoria `<3.2%` dos bits de FP32; amostragem estratificada e Gromov com zero vazamento de validação.
- **Estabilidade numérica:** `0` execuções com `nan_detected=True` em **240** treinos; reprodutibilidade pós-treino com diferença máxima `0.0` em mAP/distorção nas 60 execuções; certificado de Banach `192/192` nos modelos novos; `total_layer_muls=0` em **240/240** treinos.
- **Integridade:** snapshot antigo de 56 arquivos (`EXP-001` + `EXP-002 run_01/02`) inalterado (`missing=[]`, `changed=[]`) e `git diff` vazio para `EXP-001/resultados`, `run_01`, `run_02` e `run_03`; o JSON da rodada registra `78` arquivos anteriores verificados com `inalterado=True`.
- **Tempo:** `979.1s` (~16,3 min) em 8 workers (`713.9s` treino + `244.1s` pós-treino + `20.7s` baselines), acima do orçamento nominal de ~10–13 min (630–780s) em razão de 240 treinos de 400 passos; registrado honestamente.
- **Escopo:** 192 treinos novos + 48 do controle `Static-v4`; 60 pós-treinos (24 por modelo novo + 12 do controle) em $c^*_J$; 4 baselines representativos retreinados (`Euc-FP32 d=64`, `Static run_02 d=32`, `Banach-R8 run_02 d=32`, `NL-Rad run_03 d=32`).

---

## 1. Nota de implementação (decisões documentadas no Adendo v4)

- **Arquitetura:** `Shift-Sat` $\sigma_{\text{sat}}(z)=\operatorname{clip}(z,-1,1)+2^{-2}(z-\operatorname{clip}(z,-1,1))$; núcleo `Sparse-CSD-Banach` Top-$K$ por linha com tabela CSD exata por `popcount` e atenuação inteira $m_i\in\{0,1,2,3\}$; leitura `CSD-2` por coordenada; injeção $x̃_0=\sigma_{\text{sat}}(\text{HypT3Shift}_{\text{in}}(x))$.
- **Bits/ops:** em $d=32$ (dados reais de todos os 48 treinos selecionados por modelo): `5916.16 bits = 0.7222 KB = 2.948%` de `Euc-FP32 d=64`; $d=16$: `2530.56 bits = 0.3089 KB`. `popcount` médio `3.0` (K=3) e `7.0` (K=7 em d=32; `6.824` em d=16); `core_nnz` médio `96` (K=3) e `224` (K=7) em d=32; $L_{\max}=0.9375$ (K=3), `0.875` (K=7 em d=32; média `0.9036` em d=16); $\rho_{\max}=0.96875$ (K=3) e `0.9375` (K=7 em d=32).
- **Perda/treino:** mantidos `steps=400`, `AdamW lr=0.04`, warmup linear 25, cosseno com piso `0.008`, `grad_clip=2.0`, warmup de quantização de 60 passos (interpolação no espaço de pesos: contínuo denso normalizado $W/\overline{|W|}\sqrt{K/d}$ → Top-$K$ + STE ternário), `L_eq` normalizada (`stopgrad`, $\lambda_{\text{eq}}=0.25$), $\lambda_{\text{anc}}=1.0$, $\lambda_{\text{root}}=0.1$, $\lambda_{\text{rad}}=0.15$ (hinge na média $\tilde r\in[0.65,0.95]$), $\lambda_{\text{gromov}}=0.25$ com escala positiva aprendível livre.
- **Distorção L1 (registrada no Adendo v4 §24):** sob a amostragem estratificada obrigatória (30% locais + 30% ancestral-descendente + 40% uniformes), o termo quadrático da `run_03` sobrepondera pares curtos e colapsa a escala radial em diagnósticos; a `run_04` usa a distorção relativa absoluta $\operatorname{mean}|\hat d-d_T|/\max(d_T,1)$, alinhada à métrica oficial. Essa decisão foi formalizada na teoria antes da grade oficial.
- **Leitura `CSD-2`:** treino com relaxação contínua nos primeiros 200 passos e annealing QAT (`smoothstep` $\beta:0\to1$) até o passo 400, com avaliação final 100% dura (`MUL=0`, 2 shifts + 1 add/sub por coordenada). Inicialização estável adotada: $k_{\text{in}}=+1$, $k_{1}=-2$, $\delta_k=2$, $s=+1$ (mantém a saturação do `Shift-Sat` ativa e evita o colapso afim na região linear $|z|<1$).
- **Controle justo:** `Hyp-T3-Shift-Static-v4` em $d=32$, mesma perda L1/Gromov, mesmo otimizador/cronograma e mesma amostragem; sem `L_eq`/warmup de esparsidade/annealing de leitura por ser estático.

## 2. Resultados Principais — $d=32$ (selecionados em $c^*_J$, inferência dura)

| Modelo | mAP_hard | Distorção (val) | MAE LCA | ROC-AUC (val) | $\tilde r$ | KB efetivo | % bits vs. Euc64 | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Hyp-T3-SparseBanach3-Sat-CSD-R8` | 0.8778 ± 0.0791 | 0.3611 ± 0.0603 | **0.552 ± 0.143** | 0.9900 | 0.702 | 0.7222 | 2.948% | **0** |
| `Hyp-T3-SparseBanach7-Sat-CSD-R8` | **0.8882 ± 0.0739** | 0.3353 ± 0.0528 | **0.562 ± 0.103** | 0.9917 | 0.616 | 0.7222 | 2.948% | **0** |
| `Hyp-T3-Shift-Static-v4` (controle) | 0.7517 ± 0.0827 | **0.2925 ± 0.0967** | 0.591 ± 0.270 | 0.9937 | 0.826 | 0.7066 | 2.884% | **0** |
| `Hyp-T3-Banach-NL-Rad-R8` (`run_03`) | 0.9197 ± 0.1778 | 0.2555 ± 0.0764 | 1.223 ± 0.365 | 0.9470 | 0.850 | 0.7072 | 2.89% | **0** |
| `Hyp-T3-Banach-R8` (`run_02`) | 0.9521 ± 0.0514 | 0.3739 ± 0.0506 | 1.284 ± 0.305 | 0.9384 | 0.777 | 0.7066 | 2.88% | **0** |
| `Hyp-T3-Shift-Static` (`run_02`) | 0.8897 ± 0.0576 | 0.2469 ± 0.0802 | 1.048 ± 0.248 | 0.9931 | 0.865 | 0.7066 | 2.88% | **0** |
| `Euc-FP32-Static d=64` (`run_02`) | 0.8654 ± 0.0719 | **0.1485 ± 0.0188** | **0.631 ± 0.037** | 0.9997 | — | 24.5000 | 100.00% | 6144 |

- Em $d=16$: `Sparse3` mAP `0.7783 ± 0.1314`, dist `0.4208`, LCA `0.601`, AUC `0.9848`; `Sparse7` `0.7516 ± 0.1852`, dist `0.4026`, LCA `0.594`, AUC `0.9866`.
- **Nota de agregação de ops:** no JSON oficial, `ops_agregado` (e os campos `adds_subs_adapt_eps010`/`core_nnz_mean` dos critérios) agrega as execuções selecionadas de $d=16$ e $d=32$; os números $d=32$-específicos reportados aqui e nas tabelas de C4/§2 foram extraídos do mesmo JSON filtrando `dim=32` (ex.: `core_nnz=96/224`, `adds_subs_R8=3292/4311`, adaptativo $\varepsilon=0,10$ `1698/1896`). O veredito de A4/C4 não muda com esse filtro.
- **Ganho geométrico real em ancestralidade/LCA:** `Sparse7 d=32` reduz o MAE LCA para `0.562` (≈ `-56%` vs `Banach-R8 run_02` `1.284` e `-54%` vs `NL-Rad run_03` `1.223`) e o erro base de ancestralidade para `4.36%` (vs `14.45%` `Banach run_02` e `12.35%` `NL-Rad run_03`). **Porém** o mAP cai para `0.8882` (abaixo de `run_02/03` e do alvo `0.93`) e a distorção `0.3353` ainda supera `0.22`, `NL-Rad` (`0.2555`) e `Static run_02` (`0.2469`).
- **Por árvore (`Sparse7 d=32`):** `bal_b2_L8` ($c^*=0.05$) `0.9498/0.3211/0.578`; `bal_b3_L6` ($0.1$) `0.9428/0.3862/0.537`; `bal_b4_L5` ($0.05$) `0.7699/0.2787/0.425`; `irregular_n600` ($0.1$) `0.8903/0.3553/0.708`. `Sparse3 d=32`: `bal_b2` `0.9543/0.3120/0.556`, `bal_b3` `0.8426/0.3375/0.451`, `bal_b4` `0.7926/0.3519/0.439`, `irregular` `0.9217/0.4431/0.763`. O `irregular` puxa a distorção para cima (0.44/0.36).
- **Ablação contra o controle justo `Static-v4`:** o controle v4 tem mAP `0.7517 ± 0.0827` (muito abaixo do `Static run_02` `0.8897`; a perda v4 com $\lambda_{\text{anc}}=1.0$ e amostragem estratificada penaliza o estático), dist `0.2925` e LCA `0.591`. O `Sparse7` supera o controle em mAP (`+18.2%` relativo) e empata em LCA/erro base (`0.562`/`4.4%` vs `0.591`/`4.3%`), mas **piora** a distorção (`0.3353` vs `0.2925`, `+14.6%`) e usa mais ops adaptativas em $\varepsilon=0.10$ (`~1896` vs `1298` ADDs/SUBs em d=32). Portanto o ganho de mAP/LCA vem da arquitetura esparsa, mas não fecha a fronteira de Pareto.

## 3. Critério A4 (Vitória Geométrica + Ranking + Sem Bimodalidade) — **REFUTADO**

| Modelo ($d=32$) | bits | MUL=0 | mAP $\ge0.93$ | std $\le0.06$ | Dist. $\le0.22$ | LCA $<0.95$ | Erro base $\le0.05$ | Pareto $\ge$ Static-v4 | Passa? |
| --- | ---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| `SparseBanach3` | 2.948% | Sim | 0.8778 ✗ | 0.0791 ✗ | 0.3611 ✗ | 0.552 ✓ | 0.0565 ✗ | Não (dist/err) | Não |
| `SparseBanach7` | 2.948% | Sim | 0.8882 ✗ | 0.0739 ✗ | 0.3353 ✗ | 0.562 ✓ | 0.0436 ✓ | Não (dist/err/ops) | Não |

- **Veredito:** **A4 refutado.** Nenhum dos dois modelos atinge `mAP >= 0.93` nem `std <= 0.06`; a distorção `0.335–0.361` permanece acima de `0.22` (e acima do próprio controle `Static-v4` `0.2925`). O erro base de ancestralidade `Sparse7` (`0.0436`) entra no alvo `<=0.05`, e LCA (`0.552/0.562`) supera com folga o alvo `<0.95`. Contra o controle v4 há ganho de mAP/LCA, mas a fronteira de Pareto não é fechada (distorção e ops piores; ancestralidade praticamente empatada).
- **Diagnóstico:** a combinação `Shift-Sat` + Top-K/CSD + leitura `CSD-2` é estável entre seeds (std `0.074–0.079`, sem colapso bimodal de `run_03` `0.18–0.21`) e resolve a geometria de LCA/ancestralidade (Gromov-LCA), mas o otimizador ainda escolhe uma escala radial média mais baixa do que a necessária para distorção `<=0.22`; diagnósticos mostram que um fator global $1.25$–$1.5\times$ na leitura reduziria distorção para ~`0.20`–`0.25`, mas a grade oficial manteve a leitura `CSD-2` duros e a perda prescrita.

## 4. Critério B4 (Banach 16× Inquebrável) — **CONFIRMADO (48/48)**

| Modelo | $\hat\lambda$ médio ± desvio | Faixa | $\hat\lambda<0$ | $\max\|h_{128}\|_\infty$ (máx.) | Norma ok $t=32/128$ | Queda mAP $t8\to32/128$ | Passam ambos |
| --- | ---: | --- | ---: | --- | :---: | ---: | ---: |
| `SparseBanach3` | **−0.1536 ± 0.0060** | `[-0.1696, -0.1448]` | 24/24 | 3.0508 ± 0.4026 (máx. `3.7351`) | 24/24 / 24/24 | 0.00026 ± 0.00177 | **24/24** |
| `SparseBanach7` | **−0.1578 ± 0.0045** | `[-0.1664, -0.1501]` | 24/24 | 3.0992 ± 0.3934 (máx. `4.0000`) | 24/24 / 24/24 | 0.00033 ± 0.00110 | **24/24** |

- `192/192` treinos novos com `banach_cert_ok=True`; $L_{\max}=0.9375$ (`K=3`) e `0.875` (`K=7` em $d=32$; `0.875–0.9375` em $d=16$); $\rho_{\max}=0.96875/0.9375<1$. A extrapolação 16× permanece plana em mAP/distorção (`Sparse3` mAP `0.8280→0.8278`; `Sparse7` `0.8199→0.8196`), com `0 NaN`. **B4 confirmado.**

## 5. Critério C4 (Economia $\Delta$ + Corte de Operações) — **CONFIRMADO**

| Modelo | $\varepsilon$ | Passos médios | Economia | Queda mAP média (máx.) | Raiz (prof. 0) média / máx. | Passam | ADDs/SUBs adapt. (d32) | Core nnz vs denso |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Sparse3` | 0.05 | 3.93 ± 0.67 | 50.8% | −0.0027 (0.0114) | 6.58 / 8 | 24/24 | ~2014 | 96 vs 732 (`−86.9%`) |
| `Sparse3` | 0.10 | 2.92 ± 0.68 | 63.5% | −0.0076 (0.0042) | 5.67 / 8 | 24/24 | ~1698 | |
| `Sparse3` | **0.15** | 2.38 ± 0.62 | **70.3%** | −0.0108 (0.0167) | **5.00 / 7** | 23/24 | ~1518 | |
| `Sparse7` | 0.05 | 3.43 ± 0.69 | 57.1% | −0.0084 (0.0017) | 6.08 / 8 | 24/24 | ~2300 | 224 vs 732 (`−69.4%`) |
| `Sparse7` | **0.10** | 2.51 ± 0.67 | **68.6%** | −0.0111 (0.0048) | **4.92 / 7** | **24/24** | ~1896 | |
| `Sparse7` | 0.15 | 1.99 ± 0.66 | 75.1% | −0.0097 (0.0321) | 4.29 / 7 | 23/24 | ~1655 | |

- **Economia e zero-delta:** $\varepsilon$ elegível para a raiz corrigida (`max<8`): `Sparse3` apenas `0.15` (média 70.3%); `Sparse7` `0.10` (68.6%, 24/24) e `0.15` (75.1%). A queda média de mAP é **negativa** (ganho) em todos; há quedas individuais máximas positivas (`0.0167`/`0.0321` em $\varepsilon=0.15$). Em $\varepsilon$ menores a raiz ainda permanece em 8 passos (raiz não corrigida para todos os nós).
- **Zero-delta:** `48/48` execuções em laço com `delta_x_zero=True`, `0` passos, `0` ops de núcleo e `y` idêntico ao cache.
- **Corte de ops (d32, contagem consistente por passo):** núcleo esparso `96`/`224` nnz vs `732` do `Banach-R8 run_02` (`−86.9%`/`−69.4%`); `adds_subs_R8` `3292`/`4311` vs `7493` do `Banach run_02`; adaptativo em $\varepsilon=0.10$ `1698`/`1896` vs `~3127`/`2774` estimados para o denso (redução de ops adaptativas `~46%`/`~32%`; a nível de núcleo a redução é maior). SHIFTs por passo `128` (`K=3/7`: CSD de 2 termos + `Shift-Sat` + damping), `1152` no R=8.
- **Veredito:** **C4 confirmado** (ambos os modelos têm $\varepsilon$ com economia $\ge30\%$, queda média $\le0.015$, raiz `<8` e zero-delta 48/48; corte massivo de ADDs/SUBs no núcleo).

## 6. Critério D4 (Anti-Alucinação Real + Portão Relacional) — **CONFIRMADO por `Sparse7` (AUROC saturado; `Sparse3` falha na redução)**

| Modelo | AUROC Padrão | AUROC Hard | AUROC UltraHard (subtle/chimera/cross) | Erro base anc. (100%) | Redução anc. 80% | Redução LCA 80% | Passam (AUC $\ge0.85$ e red. $\ge45\%$) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| `SparseBanach3` | 1.0000 | 1.0000 | **1.0000** (1.0/1.0/1.0) | 5.65% | **43.01%** | 2.2% | 12/24 (falha 43%<45%) |
| `SparseBanach7` | 1.0000 | 1.0000 | **1.0000** (1.0/1.0/1.0) | 4.36% | **49.83%** | 0.6% | **12/24 (passa)** |
| `Hyp-T3-Shift-Static-v4` (controle) | 1.0000 | 1.0000 | 1.0000 | 4.33% | 62.80% | 9.3% | 11/12 (passa) |
| `Static (run_02)` (rep.) | 1.0000 | 1.0000 | 1.0000 | 3.52% | 86.12% | — | (baseline) |
| `Banach-R8 (run_02)` (rep.) | 1.0000 | 1.0000 | 1.0000 | 14.45% | 25.75% | — | (baseline) |
| `NL-Rad-R8 (run_03)` (rep.) | 1.0000 | 1.0000 | 1.0000 | 15.23% | 7.14% | — | (baseline) |
| `Euc-FP32 d=64` (rep.) | 0.9762 | 0.9843 | 0.9624 (0.930/0.975/0.982) | 0.00% | 0.00% | — | (baseline) |

- **AUROC:** os modelos ternários (novos, controle e baselines) saturam em `1.0000` no OOD Padrão, Hard e **UltraHard**, inclusive `ood_subtle_noise` e `ood_chimera_interp`; o baseline FP32 fica em `0.9762/0.9843/0.9624`. O novo estresse **não** deixou de saturar para os modelos hiperbólicos/ternários (registro honesto contra a expectativa de "não trivial"); a saturação decorre do resíduo de convergência/novidade relacional.
- **Portão relacional $\vdash$:** combina margem de cone $4p(1-p)$, energia residual $\delta_R(u)+\delta_R(v)$ e novidade $\max(d_{\min}(u),d_{\min}(v))$. Ele reduz o erro base de ancestralidade para `4.36–5.65%` (vs `12–15%` na `run_03`) e melhora a seletividade: em 80% de cobertura o erro de ancestralidade cai para `3.41%` (`Sparse3`, `−43.0%`) e `2.48%` (`Sparse7`, `−49.8%`); a redução de MAE LCA é pequena (`0.6–2.2%`; em `Sparse7` o MAE LCA em 70% sobe para `0.922` vs `0.889` em 100%). O controle `Static-v4` atinge `62.8%` de redução porque parte de erro base `4.33%`.
- **Veredito:** **D4 confirmado** (existe modelo novo que satisfaz AUROC UltraHard `>=0.85` e redução `>=45%`: `Sparse7`, `49.8%`); `Sparse3` falha por pouco (`43.0% < 45%`). A AUROC `1.0` em todos os estresses deve ser lida com cautela (saturação do portão, não dificuldade suficiente do benchmark).

## 7. Latência CPU (1 thread, µs/consulta)

| Modelo | Laço R=8 | Adaptativa | Zero-Delta | Estático |
| --- | ---: | ---: | ---: | ---: |
| `SparseBanach3` (d=32) | 91.67 | 60.95 | 0.147 | — |
| `SparseBanach7` (d=32) | 94.32 | 57.00 | 0.170 | — |
| `Static-v4` (d=32) | — | — | — | 19.25 |
| `Static (run_02)` (rep.) | — | — | — | 16.16 |
| `Euc-FP32-Static d=64` (rep.) | — | — | — | 0.25 |
| `Banach-R8 (run_02)` (rep.) | 64.60 | 38.39 | 0.100 | — |
| `NL-Rad-R8 (run_03)` (rep.) | 66.55 | 22.60 | 0.100 | — |

A parada adaptativa reduz a latência em ~1.5–1.7× vs o laço; o zero-delta é ~550× mais rápido que o laço e ~1.7× mais rápido que o `Euc-FP32` estático. O laço completo em PyTorch eager continua ~5× mais lento que o `Static-v4` e ~370× mais lento que o FP32 estático.

## 8. Diagnóstico e lições

1. **B4 e C4 resolvidos com folga:** a tabela CSD por `popcount` + atenuação $m_i$ garante $L_i\le15/16$ e contração 16× estável (`48/48`), enquanto o Top-$K$ corta o núcleo denso em `86.9%`/`69.4%` de nnz e a parada $\Delta$ mantém economia `68–75%` sem perda média de mAP.
2. **Ganho real em LCA/ancestralidade:** Gromov-LCA + `CSD-2`/`Shift-Sat` derrubaram o MAE LCA de `~1.25` (`run_02/03`) para `0.55–0.56` e o erro base de ancestralidade de `~12–15%` para `4.4–5.7%`; a variância de mAP entre seeds caiu de `0.18–0.21` para `0.074–0.079` (sem colapso bimodal).
3. **A4 refutado pela distorção e mAP:** o modelo estável (`Sparse7`) tem mAP `0.888` e distorção `0.335`; `NL-Rad run_03` mantém distorção melhor (`0.255`) e `Banach run_02` mantém mAP melhor (`0.952`). A análise de fator de escala mostra que a geometria aprendida está próxima (fator `1.25–1.5` na leitura levaria distorção a `~0.21`), mas a leitura `CSD-2` dura e a perda prescrita não empurram essa escala; o controle `Static-v4` também fica em distorção `0.2925`, confirmando que a perda v4 (L1 + λanc=1.0 + amostragem estratificada) favorece LCA/ancestralidade em detrimento de distorção absoluta.
4. **D4 confirmado mas com asterisco:** `Sparse7` atinge redução `49.8%` em 80% de cobertura; `Sparse3` fica em `43.0%`; a AUROC UltraHard permanece saturada em `1.0000` em todos os modelos ternários (o baseline FP32 fica em `0.9624`), então o teste ainda não é tão difícil quanto desejado.
5. **Próximos passos sugeridos (`run_05`, sem tocar `run_04`):** (i) ancorar a escala radial absoluta na leitura `CSD-2` (ou inicializar/regular a leitura para a faixa `~1.3–1.5×` que minimiza distorção) mantendo LCA; (ii) reduzir a dominância de `λ_anc=1.0`/pares locais ou usar currículo de distorção para baixar `dist<=0.22` sem perder mAP; (iii) tornar o `OOD-UltraHard` realmente não saturado (ex.: quimeras mais próximas do manifold, ruído menor, ou gate sem o resíduo de convergência como componente dominante); (iv) kernel vetorizado para latência.

## 9. Reprodutibilidade e Arquivos

- **Comando:** `python -m src.run_experiment_exp002_run04 --workers 8 --budget-seconds 900`
- **JSON oficial:** `resultados/run_04/resultado_exp002_run_04.json`
- **CSVs (18):** `resultados_por_execucao.csv`, `resultados_selecionados.csv`, `selecao_curvatura.csv`, `resumo_por_modelo_dim_arvore.csv`, `resumo_por_modelo_dim.csv`, `comparacao_baselines.csv`, `extrapolacao_r8_para_r32.csv`, `extrapolacao_r8_para_r128.csv`, `extrapolacao_curvas.csv`, `parada_adaptativa_resumo.csv`, `parada_adaptativa_por_execucao.csv`, `parada_adaptativa_por_profundidade.csv`, `zero_delta.csv`, `ood_ultrahard_por_execucao.csv`, `ood_ultrahard_resumo.csv`, `latencia_cpu.csv`, `ops_por_consulta.csv`, `criterios_run04.csv`.
- **Gráficos (4):** `grafico_01_precisao_e_variancia_run04.png`, `grafico_02_extrapolacao_16x_sparse_csd.png`, `grafico_03_parada_delta_e_ops.png`, `grafico_04_ood_ultrahard_e_risco_cobertura.png`.
- **Teoria:** Adendo v4 em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`; hipótese em `hipotese_run04.md`.
- **Imutabilidade:** `EXP-001/resultados/*` e `EXP-002/resultados/run_01` + `run_02` + `run_03` inalterados (snapshot antigo 56/56 + `git diff` limpo; JSON interno 78/78 `inalterado=True`).
