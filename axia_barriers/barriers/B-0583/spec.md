# B-0583 — Cascata de Autocondicionamento por Erros Próprios no Histórico

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Cascata de Autocondicionamento por Erros Próprios no Histórico

### Natureza da afirmação

Cada erro proprio aceito no historico contamina os turnos seguintes: erro acumulado = c*T/(1+c*T); o verificador Axia reduz a taxa de aceitacao c por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| c | taxa de aceitacao de erros base | c > 0 | taxa | 0.1 |
| turns | turnos de cascata | turns >= 1 inteiro | turnos | 10 |
| reducao | reducao Axia da contaminacao | 2 <= reducao <= 50 inteiro | divisor | 10 |

### Equações e modelo

\[ erro_base = (c * turns) / (1 + c * turns) \]

\[ erro_axia = ((c / reducao) * turns) / (1 + (c / reducao) * turns) \]

\[ contaminacao = c * turns \]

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

O programa Axia calcula erro acumulado 0.5 apos 10 turnos com c=0.1. O verificador Axia divide c por 10: erro 0.0909 (reducao 5.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
