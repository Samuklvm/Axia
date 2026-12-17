# Conclusão — `EXP-001`: Camada Tropical-Ternária Bipolar Hiperbólica ($\mathbb{T}_3\text{-}\mathbb{H}^n$)

- **Rodada:** `resultados/run_01/`
- **Data de Execução:** 2026-12-17
- **Commit de Execução:** `8dca8fe` (correção de análise pós-execução registrada em commit posterior)
- **Seeds:** `[42, 137, 2026]`
- **Smoke Tests:** `pytest src/test_exp001.py` — **6/6 aprovados** (incluindo regressão de underflow/`NaN` no operador tropical suave com suporte vazio).
- **Estabilidade:** `0` execuções com `nan_detected=True` e `0` campos não-finitos entre 1.056 execuções.

---

## 1. Escopo Executado (Política de Orçamento CPU)

O orçamento pré-registrado de ~20 minutos (`1200s`) foi **excedido pela grade completa** (tempo estimado: `1985.2s`). Aplicou-se a política da Seção 2.5 de `hipotese.md`:

- **Estágio 1 (varredura completa de $c$):** $d \in \{4, 8, 16\}$, 5 modelos, 4 árvores, 3 seeds, $c \in \{0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 4\}$ para modelos hiperbólicos — **936 execuções** (`666.2s`).
- **Estágio 2 (alta dimensão em $c^*$):** $d \in \{32, 64\}$ nos melhores $c^*$ por `(modelo, árvore)` — **120 execuções** (`262.1s`).
- **Total:** **1.056 execuções**, documentadas explicitamente no campo `escopo` do JSON da rodada.

## 2. Resultados Principais (Inferência Dura Real)

Médias entre as 4 árvores e 3 seeds (modelos hiperbólicos avaliados em $c^*$ por árvore/dimensão):

| Modelo | $d$ | mAP_hard | Distorção (val) | ROC-AUC (val) | KB efetivo | MULs (2 camadas) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `Euc-FP32` | 64 | **0.8654** | **0.1485** | **0.9997** | 24.500 | 6.144 |
| `Hyp-FP32` | 64 | 0.8852 | 0.2387 | 0.9921 | 24.500 | 6.144 |
| `Hyp-FP32` | 16 | 0.8254 | 0.2269 | 0.9932 | 3.125 | 768 |
| `Euc-T3` | 16 | 0.6699 | 0.2649 | 0.9870 | 0.289 | 32 |
| `Hyp-T3-Lin` | 16 | 0.5393 | 0.3476 | 0.9437 | 0.282 | **0** |
| `Hyp-T3-Trop` | 16 | 0.3604 | 0.5364 | 0.8482 | 0.469 | **0** |

- O `Hyp-T3-Lin` em $d = 16$ usa **1,15%** dos bits efetivos de `Euc-FP32 (d=64)` e tem `MUL = 0`, mas não atinge mAP, distorção ou AUC comparáveis.
- O `Hyp-T3-Trop` em $d = 16$ usa **1,92%** dos bits efetivos e `MUL = 0`, mas fica ainda mais distante dos baselines em todas as métricas.
- `Hyp-FP32 (d=64)` iguala/supera ligeiramente `Euc-FP32 (d=64)` em mAP, mas com distorção maior e o mesmo custo de bits/`MUL`s; não há ganho de compressão sem ternariedade.

## 3. Critérios Falsificáveis

### Critério 1 (Eficiência Extrema) — **REFUTADO no `run_01`**

Nenhum modelo `Hyp-T3-Lin` ou `Hyp-T3-Trop` com $d \le 16$ igualou ou superou `Euc-FP32 (d=64)` em mAP (ou no par distorção + AUC) com `< 5%` dos bits efetivos e `MUL = 0`:

- Melhor ternário hiperbólico em baixa dimensão: `Hyp-T3-Lin (d=16)` com mAP `0.5393` vs. `0.8654` do baseline (`-0.3261`), distorção `0.3476` vs. `0.1485`, AUC `0.9437` vs. `0.9997`.
- A restrição de memória (`< 5%`) e `MUL = 0` foi cumprida, mas o desempenho não.

### Critério 2 (Constante Invariante $\chi^*$) — **REFUTADO no `run_01`**

Coeficiente de variação $\text{CV}(\chi^*) = \sigma/\mu$ através de $(b, L, d)$:

| Modelo | CV ($d \le 16$, todas árvores) | CV ($d \le 16$, balanceadas) | CV (todas $d$, balanceadas) |
| --- | ---: | ---: | ---: |
| `Hyp-FP32` | 26,51% | 28,11% | 28,52% |
| `Hyp-T3-Lin` | 50,85% | 52,48% | 67,69% |
| `Hyp-T3-Trop` | 42,99% | 45,78% | 40,85% |

Todos os valores ficam bem acima do limiar pré-registrado de `15%`. O candidato a invariante $\chi^*$ **não se sustenta** nos dados desta rodada.

## 4. Diagnóstico e Próximos Passos

1. **Escala ternária fixa/quantização agressiva:** nos modelos `Hyp-T3-*`, a escala média absoluta colapsa muitos pesos para zero e limita a capacidade de projeção geométrica em dimensões pequenas; `Hyp-T3-Trop` sofre ainda mais pela competição bipolar via `max`.
2. **Curvatura ótima instável entre árvores/dimensões:** os $c^*$ selecionados variam de `0.01` a `4.0` (por exemplo, `Hyp-T3-Trop`: `0.25` na irregular vs. `0.5` nas balanceadas; `Hyp-FP32`: `0.25` a `4.0`), consistente com o alto CV de $\chi^*$.
3. **Próxima rodada sugerida (`run_02`, nunca sobrescrever `run_01`):** investigar escalas de quantização por camada/neurônio, inicialização e orçamento de passos, além de normalização tangente, mantendo os mesmos critérios falsificáveis e registrando o novo escopo.
