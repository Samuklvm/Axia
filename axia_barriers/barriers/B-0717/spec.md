# B-0717 — Quebra de Leis de Conservação em Simuladores Neurais de Física

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Quebra de Leis de Conservação em Simuladores Neurais de Física

### Natureza da afirmação

Simulador neural viola conservacao passos*erro por passo; a projecao simpatica Axia reduz o erro por passo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| passos | passos de simulacao | passos >= 1 inteiro | passos | 100 |
| erro_passo | violacao base por passo | erro_passo > 0 | violacao/passo | 0.02 |
| fator | reducao Axia da violacao | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ violacao_base = passos * erro_passo \]

\[ violacao_axia = passos * erro_passo / fator \]

\[ erro_passo_axia = erro_passo / fator \]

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

O programa Axia calcula violacao 2.0 em 100 passos com erro 0.02. A projecao Axia reduz para 0.5 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
