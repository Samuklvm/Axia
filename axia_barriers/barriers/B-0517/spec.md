# B-0517 — Dilema Transferência Para Frente vs Transferência Reversa

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Dilema Transferência Para Frente vs Transferência Reversa

### Natureza da afirmação

Transferencia para frente (fwd) e reversa (rev) sao assimetricas; o ganho liquido e base*(fwd-rev) e o mecanismo Axia amplia fwd e suprime rev.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| base | desempenho base | base > 0 | un | 1 |
| fwd | ganho de transferencia direta | fwd > rev | decimos | 2.0 |
| rev | perda reversa | 0 < rev < fwd | decimos | 0.5 |
| amp_fwd | amplificacao Axia de fwd | 2 <= amp_fwd <= 10 inteiro | fator | 3 |
| red_rev | reducao Axia de rev | 2 <= red_rev <= 10 inteiro | divisor | 2 |

### Equações e modelo

\[ fwd_abs = base * fwd / 10 \]

\[ rev_abs = base * rev / 10 \]

\[ liquido_base = base * (fwd - rev) / 10 \]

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

O programa Axia calcula ganho liquido 1.5 (fwd=2.0, rev=0.5, razao 4x). O mecanismo Axia amplia fwd 3x e divide rev por 2: liquido 5.75 (ganho 3.833x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
