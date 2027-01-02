# B-0626 — Colapso de Propagação de Sinal na Inicialização

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso de Propagação de Sinal na Inicialização

### Natureza da afirmação

Com ganho inicial g<1 o sinal decai como 1/(1+(1-g)*layers); a inicializacao Axia com g proximo de 1 preserva a propagacao.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| g | ganho inicial base | 0 < g < 1 | fator/camada | 0.8 |
| layers | profundidade | layers >= 1 inteiro | camadas | 50 |
| g_axia | ganho inicial Axia | 0 < g_axia <= 1 | fator/camada | 0.99 |

### Equações e modelo

\[ sinal_base = 1 / (1 + (1 - g) * layers) \]

\[ sinal_axia = 1 / (1 + (1 - g_axia) * layers) \]

\[ decaimento_base = (1 - g) * layers \]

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

O programa Axia calcula sinal 0.0909 com g=0.8 em 50 camadas (decaimento 10). A inicializacao Axia g=0.99 reduz o decaimento para 0.5: sinal 0.667 (ganho 7.333x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
