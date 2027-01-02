# B-0646 — Client Drift em Aprendizado Federado Heterogêneo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Client Drift em Aprendizado Federado Heterogêneo

### Natureza da afirmação

Clientes heterogeneos derivam por eps*E passos locais; a variavel de controle Axia reduz a divergencia efetiva por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| eps | heterogeneidade entre clientes | eps > 0 | divergencia | 0.4 |
| passos | passos locais por rodada | passos >= 1 inteiro | passos | 10 |
| fator | reducao Axia do drift | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ drift_base = eps * passos \]

\[ drift_axia = eps * passos / fator \]

\[ razao = eps / (eps / fator) \]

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

O programa Axia calcula drift 4.0 com eps=0.4 e 10 passos locais. A variavel de controle Axia reduz para 1.0 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
