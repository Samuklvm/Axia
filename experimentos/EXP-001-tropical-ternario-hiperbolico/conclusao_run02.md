# Conclusão — `EXP-001` `run_02`: Bit-Shift Diádico (`Hyp-T3-Shift`), RMS (`Hyp-T3-Shift-RMS`) e MaxBlock (`Hyp-T3-MaxBlock`)

- **Rodada:** `resultados/run_02/` (a `resultados/run_01/` permaneceu intacta — SHA-256 do JSON verificado no início e no fim da execução)
- **Data de Execução:** 2026-12-17
- **Commit de Execução:** `d76cfd1`
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp001.py` — **9/9 aprovados** (inclui gradiente não-nulo para $W_{ij}=0$ e $s_i$, `0 NaN`, `MUL=0` exato e norma tangente controlada em $d=64, c=4.0$)
- **Estabilidade:** `0` execuções novas com `nan_detected=True` e `0` campos não-finitos em 936 execuções novas.

---

## 1. Escopo Executado

- **Novas execuções (`run_02`):** **936** (`864` no estágio 1 + `72` no estágio 2).
- **Referência reutilizada de `run_01` (sem retreinar):** **432** execuções de `Euc-FP32`, `Euc-T3` e `Hyp-FP32` (mesmas árvores, seeds e protocolo).
- **Total combinado:** **1.368 execuções**.
- **Política de orçamento CPU aplicada:** projeção da grade completa dos novos modelos `2359.1s` > `1200s` → varredura completa de $c$ em $d \in \{4,8,16\}$ para os 3 novos modelos e $d \in \{32,64\}$ nos melhores $c^*$ por `(modelo, árvore)`. Tempos: estágio 1 `791.9s`, estágio 2 `289.0s`; tempo total `1084.7s` (~18,1 min). Escopo documentado no campo `escopo` do JSON.

## 2. Auditoria Retroativa de `run_01` (sem retreinar)

Arquivo: `resultados/run_02/auditoria_r_tilde_run01.json`.

Coeficiente de variação ($\sigma/\mu$, populacional) de $\tilde{r}^* = \sqrt{c^*}\, r_{\text{med}}$ e de $\sqrt{c^*}\, R_{\text{hyp}}$:

| Modelo (`run_01`) | CV($\tilde{r}^*$) $d\le16$, todas | CV($\sqrt{c^*}R_{\text{hyp}}$) $d\le16$, todas | CV($\tilde{r}^*$) todas $d$, balanceadas | CV($\tilde{r}^*$) todas $d$, todas |
| --- | ---: | ---: | ---: | ---: |
| `Hyp-FP32` | 7,19% | 27,43% | 2,46% | 6,37% |
| `Hyp-T3-Lin` | 32,21% | 36,63% | 50,57% | 52,42% |
| `Hyp-T3-Trop` | 30,69% | 44,62% | 25,24% | 23,84% |

- A hipótese de que $\tilde{r}^* = \sqrt{c^*}\,r_{\text{med}}$ (sem dividir por $\ln b$) é mais estável do que $\chi^*$ se confirma para `Hyp-FP32` (CV cai de `26,5%` para `7,2%` em $d\le16$ e `2,5%` nas balanceadas).
- Porém, para `Hyp-T3-Lin` e `Hyp-T3-Trop`, $\tilde{r}^*$ continua com CV `~24–52%`; a instabilidade não era apenas o fator $\ln b$.
- O raio hiperbólico adimensional $\sqrt{c^*}\,R_{\text{hyp}}$ é **menos** estável que $\tilde{r}^*$ em todos os modelos (CV `27–137%`).

## 3. Resultados Principais (`run_02`, inferência dura real)

Médias entre árvores e seeds (modelos hiperbólicos em $c^*$ por árvore/dimensão):

| Modelo | $d$ | mAP_hard | Distorção (val) | ROC-AUC (val) | KB efetivo | % bits vs. ref | MULs | SHIFTs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Euc-FP32` (ref.) | 64 | 0.8654 | 0.1485 | 0.9997 | 24.500 | 100,00% | 6.144 | 0 |
| `Hyp-FP32` (ref.) | 64 | **0.8852** | 0.2387 | 0.9921 | 24.500 | 100,00% | 6.144 | 0 |
| `Hyp-T3-Shift` | 4 | 0.2727 | 0.5364 | 0.8883 | 0.0655 | 0,27% | 0 | 8 |
| `Hyp-T3-Shift` | 8 | 0.5644 | 0.5202 | 0.9516 | 0.1375 | 0,56% | 0 | 16 |
| `Hyp-T3-Shift` | 16 | 0.7984 | 0.3520 | 0.9806 | 0.3011 | 1,23% | 0 | 32 |
| `Hyp-T3-Shift` | 32 | **0.8864** | 0.4909 | 0.9858 | 0.7066 | **2,88%** | **0** | 64 |
| `Hyp-T3-Shift` | 64 | **0.8960** | 0.4307 | 0.9885 | 1.8306 | 7,47% | 0 | 128 |
| `Hyp-T3-Shift-RMS` | 4–64 | 0.014–0.116 | 0.396–0.970 | 0.506–0.650 | 0.0655–1.8306 | 0,27–7,47% | 0 | 10–130 |
| `Hyp-T3-MaxBlock` | 4–64 | 0.063–0.280 | 0.638–0.723 | 0.573–0.756 | 0.2110–2.2837 | 0,86–9,32% | 0 | 16–256 |

- **`Hyp-T3-Shift`** resolve o colapso do `Hyp-T3-Lin`: escala diádica aprendível por neurônio mantém o ganho dinâmico sem multiplicações, com norma tangente controlada. Em $d=16$ sobe de mAP `0.5393` (`Hyp-T3-Lin`) para **`0.7984`**.
- **`Hyp-T3-Shift-RMS` colapsa** (mAP ≤ `0.116`): normalizar a norma RMS para ~1 antes de $\exp_0^c$ destrói a escala do vetor tangente usado pelo alvo de distorção (a rede perde a amplitude necessária para codificar distâncias).
- **`Hyp-T3-MaxBlock` piora** em relação ao `Hyp-T3-Trop` original: substituir o max global por 2 blocos com max-pooling não recupera capacidade; o problema do operador tropical não era apenas winner-takes-all global.
- `Hyp-T3-Shift d=32` atinge o maior mAP entre todos os modelos ternários, mas a distorção continua alta (`0.4909` vs. `0.1485` da referência) — o ganho de mAP não vem acompanhado de preservação métrica.

## 4. Critérios Falsificáveis

### Critério 1 (original: $d\le16$, $<5\%$ bits, `MUL=0`) — **REFUTADO**
- Melhor novo modelo em $d\le16$: `Hyp-T3-Shift d=16`, mAP `0.7984` vs. `0.8654` de `Euc-FP32 d=64` (`-0.0670`), apesar de `1,23%` dos bits e `MUL=0`.

### Critério 1b (Pareto puro: qualquer $d$, $<5\%$ bits, `MUL=0`) — **CONFIRMADO via mAP por `Hyp-T3-Shift d=32`**
- `Hyp-T3-Shift d=32`: mAP `0.8864` ≥ `0.8654`, `0.7066 KB` = **`2,88%`** dos bits de `Euc-FP32 d=64`, `MUL=0` exato.
- Ressalva honesta: o critério de desempenho é satisfeito por mAP; no par distorção+AUC não passa (distorção `0.4909` > `0.1485`; AUC `0.9858` < `0.9997`). A afirmação válida é: **há um ponto ternário com bit-shift, `MUL=0` e `<5%` dos bits que iguala/supera a referência em mAP**.

### Critério 2b (invariante revisado: CV($\tilde{r}^*$) < 15%) — **MISTO / PARCIALMENTE REFUTADO**
| Modelo | CV($\tilde{r}^*$) $d\le16$, todas | CV($\tilde{r}^*$) $d\le16$, balanceadas | CV($\tilde{r}^*$) todas $d$, balanceadas | Critério <15% |
| --- | ---: | ---: | ---: | --- |
| `Hyp-FP32` | 7,19% | 2,99% | 2,46% | **Confirmado** |
| `Hyp-T3-Shift` | 29,67% | 34,60% | 26,64% | Refutado |
| `Hyp-T3-Shift-RMS` | 51,53% | 50,68% | 38,15% | Refutado |
| `Hyp-T3-MaxBlock` | 10,75% | 11,45% | 12,15% | **Confirmado** (mas desempenho baixo, mAP ≤ 0,28) |

- $\tilde{r}^*$ é um invariante empírico forte para `Hyp-FP32` e `Hyp-T3-MaxBlock` (CV ~`2,5–12%`), mas não para os modelos ternários aditivos/diádicos de melhor desempenho (`Hyp-T3-Shift`: ~`27–35%`). O critério global falha para a família de modelos que resolve o Critério 1b.

## 5. Diagnóstico e Próximos Passos

1. **Escala diádica funciona:** `Hyp-T3-Shift` é a primeira camada ternária a combinar `MUL=0`, `<5%` dos bits e mAP acima da referência FP32 (`d=32`).
2. **Gargalo restante é geométrico:** a distorção alta em `Hyp-T3-Shift d=32` indica que a topologia hierárquica é preservada em rankings (mAP/AUC altos), mas as distâncias geodésicas não. Próximo passo sugerido (`run_03`, sem tocar em `run_01`/`run_02`): regularização explícita de distorção local/calibração de norma em `Hyp-T3-Shift`, ou escala diádica compartilhada por bloco, mantendo `MUL=0`.
3. **Não repetir:** normalização RMS em potência de 2 antes de $\exp_0^c$ (`Hyp-T3-Shift-RMS` colapsa) e max-pooling em 2 blocos (`Hyp-T3-MaxBlock` piora o operador tropical).
4. **`run_02` é imutável** como `run_01`; qualquer nova hipótese deve gerar `resultados/run_03/`.
