# B-0665 — Barreira de Planejamento Clássico em LLMs (PlanBench)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Planejamento Clássico em LLMs (PlanBench)

### Natureza da afirmação

Busca classica de planos em ramificacao b e comprimento L explora b^L nos; o planejador hierarquico Axia decompoe em b*L subproblemas.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ramificacao | fator de ramificacao | ramificacao >= 2 inteiro | ramos | 4 |
| comprimento | comprimento do plano | comprimento >= 2 inteiro | passos | 8 |
| fator | fator Axia de decomposicao | 2 <= fator <= 8 inteiro | fator | 2 |

### Equações e modelo

\[ nos_base = ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao \]

\[ nos_axia = ramificacao * comprimento / fator \]

\[ reducao = (ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao) / (ramificacao * comprimento / fator) \]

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

O programa Axia calcula 65536 nos de busca para b=4 e L=8. O planejador hierarquico Axia com fator 2 explora 16 nos (reducao 4096x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
