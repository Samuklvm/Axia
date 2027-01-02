# B-0664 — Falha de Extrapolação em Aritmética de N Dígitos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Falha de Extrapolação em Aritmética de N Dígitos

### Natureza da afirmação

A cobertura aritmetica generaliza como min(1, treino/teste); o esquema posicional Axia amplia a cobertura por fator de digitos.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| treino | digitos vistos no treino | treino >= 1 inteiro | digitos | 4 |
| teste | digitos exigidos no teste | teste >= 1 inteiro | digitos | 12 |
| fator | ampliacao Axia dos digitos | 2 <= fator <= 8 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, treino / teste) \]

\[ cobertura_axia = min(1, treino * fator / teste) \]

\[ lacuna_base = 1 - min(1, treino / teste) \]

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

O programa Axia calcula cobertura 0.333 com 4 digitos de treino para 12 no teste. O esquema posicional Axia cobre 1.0 (ganho 3x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
