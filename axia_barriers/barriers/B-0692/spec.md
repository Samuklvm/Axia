# B-0692 — Sensibilidade Caótica à Formatação de Prompts

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Sensibilidade Caótica à Formatação de Prompts

### Natureza da afirmação

Sensibilidade a formatacao degrada o acerto para 1/(1+eps*formatos); a canonizacao Axia reduz eps por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| eps | sensibilidade base a formatos | eps > 0 | sensibilidade | 0.1 |
| formatos | variacoes de formato | formatos >= 1 inteiro | variacoes | 10 |
| fator | reducao Axia da sensibilidade | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ acuracia_base = 1 / (1 + eps * formatos) \]

\[ acuracia_axia = 1 / (1 + eps * formatos / fator) \]

\[ carga_base = eps * formatos \]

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

O programa Axia calcula acuracia 0.5 com eps=0.1 e 10 formatos. A canonizacao Axia reduz o eps por 4: acuracia 0.8 (ganho 1.6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
