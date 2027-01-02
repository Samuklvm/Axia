# B-0693 — Vulnerabilidade a Exemplos Adversariais e Overfitting Robusto

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Vulnerabilidade a Exemplos Adversariais e Overfitting Robusto

### Natureza da afirmação

Perturbacao adversaria eps vence a margem m com erro eps/(eps+m); o smoothing Axia reduz o eps efetivo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| eps | perturbacao adversarial base | eps > 0 | un | 0.03 |
| margem | margem de robustez | margem > 0 | un | 0.1 |
| fator | reducao Axia da perturbacao | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ erro_base = eps / (eps + margem) \]

\[ erro_axia = (eps / fator) / (eps / fator + margem) \]

\[ eps_axia = eps / fator \]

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

O programa Axia calcula erro adversarial 0.231 com eps=0.03 e margem 0.1. O smoothing Axia com eps=0.0075 reduz para 0.0698 (ganho 3.308x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
