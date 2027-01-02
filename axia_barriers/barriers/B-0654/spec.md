# B-0654 — Barreira de Coerência em Modelos de Linguagem por Difusão Discreta

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Coerência em Modelos de Linguagem por Difusão Discreta

### Natureza da afirmação

Difusao discreta acumula erro eps por passo de desmascaramento: coerencia = 1/(1+eps*T); o cronograma Axia reduz eps por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| eps | erro base por passo | eps > 0 | erro/passo | 0.02 |
| steps | passos de desmascaramento | steps >= 1 inteiro | passos | 50 |
| fator | reducao Axia do erro | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ erro_base = eps * steps \]

\[ erro_axia = eps * steps / fator \]

\[ coerencia_base = 1 / (1 + eps * steps) \]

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

O programa Axia calcula coerencia 0.5 com eps=0.02 em 50 passos (erro 1.0). O cronograma Axia reduz o erro para 0.25: coerencia 0.8 (ganho 1.6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
