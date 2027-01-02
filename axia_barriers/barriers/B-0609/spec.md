# B-0609 — Limite de Esparsidade de Poda (Lottery Ticket / Layer Collapse / Depth e Width Pruning / Recuperação Pós-Poda)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Esparsidade de Poda (Lottery Ticket / Layer Collapse / Depth e Width Pruning / Recuperação Pós-Poda)

### Natureza da afirmação

Podar fracao p dos pesos reduz parametros mas colapsa camadas se a fracao sobrevivente nao respeitar o caminho minimo; o mecanismo Axia repara caminhos e recupera fator de sobrevivencia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| params | parametros originais | params > 0 | pesos | 1000000 |
| podados | pesos podados base | podados >= 0 | pesos | 900000 |
| recuperados | pesos recuperados Axia (por caminho) | recuperados >= 0 | pesos | 360000 |
| custo_recuperacao | custo por recuperacao | 2 <= custo_recuperacao <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ sobreviventes_base = params - podados \]

\[ sobreviventes_axia = params - podados + recuperados \]

\[ frac_base = (params - podados) / params \]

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

O programa Axia calcula 10% de sobreviventes (100k de 1M) com poda de 900k. O reparo de caminhos Axia recupera 360k pesos: 46% de sobreviventes (ganho 4.6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
