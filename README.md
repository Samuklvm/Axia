# Axia — Laboratório de Pesquisa Fundamental em IA e Linguagem de Programação (`.ax`)

**Axia** é uma iniciativa de pesquisa fundamental voltada a construir, a partir de primeiros princípios matemáticos e computacionais, uma nova base para sistemas de Inteligência Artificial e uma nova linguagem de programação (extensão `.ax`) ancorada no **Cálculo Formal $\Delta\Phi$**.

Este repositório opera como um **laboratório científico rigoroso, reprodutível e à prova de perda de conhecimento**: toda hipótese é formulada com critérios falsificáveis antes do código; todo experimento preserva resultados brutos e metadados de execução; e resultados negativos são documentados com o mesmo rigor de resultados positivos.

---

## Pilares Matemáticos e Computacionais

1. **Computação Orientada a Deltas ($\Delta x = 0 \implies \text{custo zero}$):** propagação esparsa guiada por variação de estado, eliminando trabalho redundante em ativações estacionárias.
2. **Geometria Não-Euclidiana ($\mathbb{H}^n$ e Álgebra de Clifford):** uso de espaços hiperbólicos (Bola de Poincaré $\mathbb{B}_c^d$) para acomodar crescimento exponencial de hierarquias em baixas dimensões e multivetores de Clifford para simetrias geométricas.
3. **Aritmética Tropical-Ternária ($\mathbb{T}_3$):** pesos estritamente em $\{-1, 0, +1\}$ combinados a operadores tropicais ($\max, +, -$), reduzindo multiplicações matriciais (GEMM) a **zero** na inferência real.
4. **Dinâmica de Atratores com Profundidade Adaptativa:** computação iterativa até convergência em pontos fixos sob demanda, em vez de pilhas rígidas de profundidade constante.
5. **Complexidade Progressiva (Linguagem `.ax`):** ergonomia simples para humanos e IAs por padrão, com controle cirúrgico de layout de memória, precisão e operadores de hardware quando necessário.

---

## Arquitetura do Repositório

| Caminho | Função |
| --- | --- |
| [`docs/manifesto.md`](docs/manifesto.md) | Princípios fundamentais e separação entre limites físico-matemáticos absolutos e gargalos de engenharia/abstração. |
| [`docs/diario_pesquisa.md`](docs/diario_pesquisa.md) | Log cronológico imutável (`YYYY-MM-DD \| Sessão #N`) de hipóteses, decisões, execuções e lições aprendidas. |
| [`docs/constantes_invariantes.md`](docs/constantes_invariantes.md) | Tabela viva de constantes críticas e invariantes empíricos (`hipótese`, `em_teste`, `validado`, `refutado`). |
| [`docs/teoria/`](docs/teoria/README.md) | Formalizações matemáticas em Markdown + LaTeX para cada novo operador ou geometria proposta. |
| [`docs/linguagem/`](docs/linguagem/00_visao_geral_axia.md) | Especificação evolutiva do Cálculo $\Delta\Phi$, sistema de tipos, semântica e sintaxe da linguagem `.ax`. |
| [`experimentos/`](experimentos/README.md) | Experimentos numerados (`EXP-XXX-nome/`) com `hipotese.md`, `src/`, `resultados/run_XX/` e `conclusao.md`. |

---

## Índice Vivo de Experimentos

| ID | Nome | Operador / Foco | Status | Conclusão Resumida |
| --- | --- | --- | --- | --- |
| `EXP-001` | [`EXP-001-tropical-ternario-hiperbolico`](experimentos/EXP-001-tropical-ternario-hiperbolico/) | Camada $\mathbb{T}_3\text{-}\mathbb{H}^n$ (Bola de Poincaré + Tropical-Ternário Bipolar sem `MUL`) | `executado` | `run_01`: Critérios 1 e 2 refutados. `run_02`: `Hyp-T3-Shift d=32` atinge mAP 0.8864 vs. 0.8654 de `Euc-FP32 d=64` com 2,88% dos bits e `MUL=0` (Critério 1b confirmado via mAP; distorção ainda alta); CV de $\tilde{r}^*$ confirma para `Hyp-FP32` e `Hyp-T3-MaxBlock`, refuta para `Hyp-T3-Shift`. |
| `EXP-002` | [`EXP-002-atrator-hiperbolico-laco`](experimentos/EXP-002-atrator-hiperbolico-laco/) | Atrator Hiperbólico Ternário em Laço: `Hyp-T3-Loop` (`run_01`), `Hyp-T3-Banach`/`Hyp-T3-Eq` (`run_02`) com parada adaptativa e portão anti-alucinação | `executado` | `run_01`: 408 treinos + 24 pós-treinos, `0 NaN`; Critérios A, B e C refutados. `Hyp-T3-Loop-R8 d=32` atinge mAP 0.9690 com iso-memória (`0.7066 KB`, 2,88% dos bits) e `MUL=0`, mas piora a distorção (`0.3730` vs. `0.2469` do estático); limite de norma $\|h_{32}\|_\infty\le4$ confirmado em 24/24, zero-delta com `0` ops confirmado em 24/24 e economia adaptativa média máxima de `20,88%` ($\varepsilon=0.10$). **`run_02`**: 420 treinos (384 novos + 36 baselines reproduzidos com diff `0.0`) + 48 pós-treinos, `0 NaN`, `792.8s`; **B2 confirmado** (Banach-R8/Eq-R8: 48/48 execuções com $\hat\lambda<0$ — `-0.1603`/`-0.1487` —, $\|h\|_\infty\le4$ e queda de mAP $\le0.02$ em $R=8\to128$, 16×), **C2 confirmado** (economia `57–76%` com perda de mAP ~0, raiz em ~2 passos, zero-delta 48/48), **A2 refutado** (`Banach-R8 d=32` mAP `0.9521`, LCA `1.284` < `1.357`, mas distorção `0.3739` > `0.22`) e **D refutado** (AUROC OOD `1.0000`, redução seletiva em 80% de cobertura `26,7–30,9%` < `40%`). **`run_03`**: 288 treinos + 48 pós-treinos (`580.2s`, `0 NaN`, `56/56` arquivos anteriores inalterados); `Hyp-T3-Banach-NL` (Shift-LeakyReLU 1-Lipschitz) e `NL-Rad` (expoente radial diádico) — **B3 confirmado** (`48/48` em $R=8\to128$, $\hat\lambda=-0,1613/-0,1575$, norma $\le2,89$), **C3 confirmado** (economia `71–81%`, queda ~0, raiz `1,8–3,1` passos, zero-delta 48/48), **A3 refutado** (`NL-Rad d=32`: mAP `0,9197`, dist `0,2555`, LCA `1,223`, erro base anc. `0,1235`) e **D3 refutado** (AUROC OOD Hard `1,0000` nos 5 estresses, redução seletiva `28,0–32,6%` < `40%`). **`run_04`**: 240 treinos (192 novos `Hyp-T3-SparseBanach3/7-Sat-CSD-R8` + 48 controle `Hyp-T3-Shift-Static-v4`) + 60 pós-treinos (`979.1s`, `0 NaN`, `192/192` certificado de Banach, `5916,16 bits = 2,948%` em d=32, `MUL=0`; arquivos anteriores inalterados); `Shift-Sat` ímpar + `Sparse-CSD-Banach` K=3/7 + leitura `CSD-2` + Gromov-LCA + `OOD-UltraHard` e portão relacional — **B4 confirmado** (`48/48`, $\hat\lambda=-0,1536/-0,1578$, norma máx. `3,74/4,00`), **C4 confirmado** (economia `68–75%`, queda média negativa, raiz máx. `7`, zero-delta 48/48, núcleo `-86,9%/-69,4%` nnz), **D4 confirmado** por `Sparse7` (AUROC UltraHard `1,0000` ainda saturada; redução de erro de ancestralidade `49,8%` em 80% de cobertura; `Sparse3` `43,0%`), **A4 refutado** (`Sparse7 d=32`: mAP `0,8882±0,0739`, dist `0,3353`, LCA `0,562`, erro base `4,36%`; LCA/ancestralidade melhoram ~55% vs `run_02/03`, mas distorção/mAP e Pareto vs `Static-v4` não fecham). **`run_05`**: 240 treinos (192 novos `Hyp-T3-SparseBanach5/7-IsoCSD-R8` + 48 controle `Hyp-T3-Shift-Static-v5`) + 60 pós-treinos (`986.5s`, `0 NaN`, `192/192` certificado de Banach, `5702,16 bits = 0,6961 KB = 2,841%` em d=32, `MUL=0`; arquivos anteriores inalterados); `IsoCSD` global 100% isotrópico (10 bits, 3 shifts + 2 add/sub por coordenada) + perda v5 70% uniformes — **B5 confirmado** (48/48, $\hat\lambda=-0,1585/-0,1608$, norma máx. `4,00`), **A5 refutado** (`Sparse7 d=32`: mAP `0,9120±0,0453`, dist `0,2157<=0,22`, LCA `0,627<0,70`, std `0,0453`, mas mAP `<0,93` e erro base de ancestralidade `15,40%` vs `4,5%`), **C5 refutado** (economia `72–73%` em ε=0,15, zero-delta 48/48, raiz máx. `7`, mas raiz satura em `8` para ε≤0,10 e ADDs/SUBs adaptativos d32 `1665/1754 > Static-v5 1369`), **D5 refutado** (AUROC UltraHard `1,0000`; redução seletiva `12,3–14,3%` << `45%`; `Static-v5` `63,6%`). O `IsoCSD` resolveu distorção/LCA/estabilidade; o rebalanceamento degradou a ancestralidade dos laços esparsos. |

---

## Governança Científica (Regras Invioláveis)

1. **Zero perda de histórico:** nunca sobrescrever ou apagar resultados anteriores; novas rodadas utilizam `run_02/`, `run_03/` ou novo ID `EXP-XXX`.
2. **Resultados negativos são ouro:** divergências, colapsos de gradiente ou derrotas para baselines clássicos são registrados com o mesmo nível de detalhe e diagnóstico causal.
3. **Reprodutibilidade completa:** todo `.json` de resultado grava `git_commit`, `timestamp`, `seeds`, `hardware` (CPU/GPU/RAM), `versoes_bibliotecas`, `hiperparametros` e `tempo_execucao_segundos`.
4. **Commits semânticos e atômicos:**
   - `chore(init): ...` / `chore(log): ...`
   - `docs(theory): ...`
   - `feat(exp-XXX): ...`
   - `result(exp-XXX): ...`

---

## Status Atual da Pesquisa

- **Fase Atual:** Fase 0 — Fundação do Laboratório Científico e Validação dos Operadores Primitivos (`Hyp-T3-Shift` na `EXP-001 run_02`; `Hyp-T3-Loop` na `EXP-002 run_01`; `Hyp-T3-Banach`/`Hyp-T3-Eq` + portão anti-alucinação na `EXP-002 run_02`; `Hyp-T3-Banach-NL`/`NL-Rad` + OOD Hard na `EXP-002 run_03`; `Shift-Sat`/`Sparse-CSD-Banach`/`CSD-2` + Gromov-LCA + `OOD-UltraHard` na `EXP-002 run_04`; `SparseBanach-IsoCSD` global + perda v5 na `EXP-002 run_05`).
- **Próximo Marco:** Fechar A5/D5/C5 da `run_05` (`A5` refutado: `Sparse7-IsoCSD d=32` já atinge `dist 0,2157<=0,22`, `LCA 0,627<0,70`, `std 0,0453<=0,06`, `2,841%` bits e `MUL=0`, mas `mAP 0,9120<0,93` e erro base de ancestralidade `15,4%` vs `4,5%`; `D5`: redução seletiva `12–14%` vs `45%`; `C5`: raiz satura em 8 para ε≤0,10 e ops adaptativos d32 `1665/1754 > Static-v5 1369`) preservando o ganho isotrópico do `IsoCSD` e restaurando `λ_anc≈1,0`/`λ_gromov≈0,25` (ou margem relacional de cone) + readout mais barato, em nova rodada imutável (`EXP-002 run_06`/`EXP-004`), sem tocar `run_01/`, `run_02/`, `run_03/`, `run_04/` nem `run_05/`.
