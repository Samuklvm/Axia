# B-0580 — Apodrecimento de Contexto Multi-Turno (Context Rot)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Apodrecimento de Contexto Multi-Turno (Context Rot)

### Natureza da afirmação

A qualidade do contexto decai com o numero de turnos: score = 1/(1+decay*turns); a compactacao Axia reduz a taxa de decaimento por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| decay | taxa de decaimento base (%) | decay > 0 | percentual/turno | 5 |
| turns | numero de turnos | turns >= 1 inteiro | turnos | 20 |
| reducao | reducao Axia do decaimento | 2 <= reducao <= 20 inteiro | fator | 5 |

### Equações e modelo

\[ score_base = 1 / (1 + (decay / 100) * turns) \]

\[ score_axia = 1 / (1 + (decay / 100 / reducao) * turns) \]

\[ degradacao = (decay / 100) * turns \]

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

O programa Axia calcula score de contexto 0.5 apos 20 turnos com decay 5%/turno. A compactacao Axia divide o decay por 5: score 0.833 (ganho 1.667x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
