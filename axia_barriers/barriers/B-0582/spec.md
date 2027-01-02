# B-0582 — Decaimento de Instruções de Sistema em Diálogos Multi-Turno (System Prompt Drift)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Decaimento de Instruções de Sistema em Diálogos Multi-Turno (System Prompt Drift)

### Natureza da afirmação

A influencia da instrucao de sistema decai com os turnos: peso = 1/(1+lam*turns); a reinjecao periodica Axia reduz os turnos efetivos por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| lam | taxa de deriva por turno | lam > 0 | 1/turno | 0.1 |
| turns | turnos de dialogo | turns >= 1 inteiro | turnos | 50 |
| reinject | periodo de reinjecao Axia | 2 <= reinject <= 50 inteiro | turnos | 10 |

### Equações e modelo

\[ peso_base = 1 / (1 + lam * turns) \]

\[ peso_axia = 1 / (1 + lam * (turns / reinject)) \]

\[ turnos_efetivos = turns / reinject \]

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

O programa Axia calcula peso de aderencia 0.167 apos 50 turnos com lam=0.1. A reinjecao Axia a cada 10 turnos reduz os turnos efetivos para 5: peso 0.667 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
