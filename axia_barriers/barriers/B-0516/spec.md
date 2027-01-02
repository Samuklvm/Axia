# B-0516 — Perda de Plasticidade Contínua (Primacy Bias / Dormant Neurons / Shrink-and-Perturb)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Perda de Plasticidade Contínua (Primacy Bias / Dormant Neurons / Shrink-and-Perturb)

### Natureza da afirmação

Neuronios dormentes acumulam com o treino continuo: a fracao ativa apos G passos cai como (1-d)^G; o mecanismo Axia aplica shrink-and-perturb reduzindo d.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ativos0 | fração ativa inicial | ativos0 > 0 | un | 1 |
| dormencia | taxa de dormencia por passo | 0 < dormencia < 100 | percentual | 10 |
| reducao | reducao Axia da dormencia | 2 <= reducao <= 20 inteiro | divisor | 4 |

### Equações e modelo

\[ ativos_base = ativos0 * (1 - dormencia / 100) * (1 - dormencia / 100) * (1 - dormencia / 100) * (1 - dormencia / 100) \]

\[ ativos_axia = ativos0 * (1 - dormencia / reducao / 100) * (1 - dormencia / reducao / 100) * (1 - dormencia / reducao / 100) * (1 - dormencia / reducao / 100) \]

\[ ganho = (1 - dormencia / reducao / 100) * (1 - dormencia / reducao / 100) * (1 - dormencia / reducao / 100) * (1 - dormencia / reducao / 100) / ((1 - dormencia / 100) * (1 - dormencia / 100) * (1 - dormencia / 100) * (1 - dormencia / 100)) \]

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

O programa Axia calcula fracao ativa 0.6561 apos 4 passos (dormencia 10%). O mecanismo Axia aplica shrink-and-perturb dividindo a dormencia por 4: fracao ativa 0.9037 (ganho 1.377x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
