# B-0667 — Lacuna de Autoformalização (Informal vs Provadores Formais)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Lacuna de Autoformalização (Informal vs Provadores Formais)

### Natureza da afirmação

Ambiguidade informal a limita a traducao formal: sucesso = 1/(1+a); o feedback do provador Axia reduz a ambiguidade por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ambiguidade | ambiguidade informal base | ambiguidade > 0 | razao | 4 |
| fator | reducao Axia da ambiguidade | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ sucesso_base = 1 / (1 + ambiguidade) \]

\[ sucesso_axia = 1 / (1 + ambiguidade / fator) \]

\[ ambiguidade_axia = ambiguidade / fator \]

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

O programa Axia calcula sucesso 0.2 com ambiguidade 4. O feedback do provador Axia reduz para 1: sucesso 0.5 (ganho 2.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
