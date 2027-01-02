# B-0575 — Penhasco Sintático em Compressão de Prompts por Perplexidade (LLMLingua Cliff)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Penhasco Sintático em Compressão de Prompts por Perplexidade (LLMLingua Cliff)

### Natureza da afirmação

Compressao de prompt alem do limiar seguro c_axia degrada a tarefa linearmente: erro = base + k*max(0, ratio - safe)/100; limitar a compressao ao limiar Axia restaura o erro base.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ratio | taxa de compressao base (%) | ratio > 0 | percentual | 50 |
| safe | limiar seguro (%) | safe > 0 | percentual | 30 |
| ratio_axia | taxa de compressao Axia (%) | ratio_axia > 0 | percentual | 25 |
| base | erro base | base > 0 | un | 1 |
| k | sensibilidade ao excesso | k > 0 | un | 4 |

### Equações e modelo

\[ excesso_base = max(0, ratio - safe) \]

\[ excesso_axia = max(0, ratio_axia - safe) \]

\[ erro_base = base + k * max(0, ratio - safe) / 100 \]

### Hipóteses

- **H1:** As variáveis e saídas pertencem aos domínios declarados na tabela.
- **H2:** A aritmética é exata em Q para a derivação simbólica e avaliada em precisão arbitrária (≥100 dígitos) no nível numérico.
- **H3:** O programa Axia reproduz o modelo com aritmética f64 determinística e asserções de faixa.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, domínios, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | Derivação simbólica SymPy + provas SMT Z3 |
| L3 | `verify_numeric.py` | mpmath ≥100 dps, `mpmath.iv` e dupla via (mpmath vs Fraction exata) |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios/fronteira com seed fixa contra invariantes |
| L5 | `verify_axia.py` | Programa Axia real compilado pelo compilador nativo e executado com asserções |
| L6 | `benchmark_axia.py` | Tipo A determinístico: bits f64 reais vs referência mpmath de 100 dígitos, 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, paridade PT/EN, barreiras anteriores |

## Mecanismo

O programa Axia calcula excesso de 20 pontos e erro 1.8 com compressao 50% (limiar 30%, base 1, k=4). O mecanismo Axia limita a compressao a 25%: erro 1.0 (ganho 1.8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
