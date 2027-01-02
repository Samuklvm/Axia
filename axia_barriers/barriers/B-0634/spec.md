# B-0634 — Paisagem Não-Convexa, Mínimos Locais, Pontos de Sela e Mal-Condicionamento da Hessiana

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Paisagem Não-Convexa, Mínimos Locais, Pontos de Sela e Mal-Condicionamento da Hessiana

### Natureza da afirmação

O numero de condicao kappa multiplica os passos de convergencia: passos = kappa; o precondicionador Axia reduz kappa por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| kappa | numero de condicao da Hessiana | kappa > 0 | razao | 1000 |
| fator | reducao Axia do condicionamento | 2 <= fator <= 100 inteiro | fator | 10 |

### Equações e modelo

\[ passos_base = kappa \]

\[ passos_axia = kappa / fator \]

\[ cond_axia = kappa / fator \]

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

O programa Axia calcula 1000 passos de convergencia para kappa=1000. O precondicionador Axia divide o condicionamento por 10: 100 passos (ganho 10x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
