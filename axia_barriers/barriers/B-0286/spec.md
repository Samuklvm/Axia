# B-0286 — Exaustão de Pool de Conexões e Portas Efêmeras (TIME_WAIT)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Exaustão de Pool de Conexões e Portas Efêmeras (TIME_WAIT)

### Natureza da afirmação

Exaustao de Pool de Conexoes e Portas Efemeras (TIME_WAIT): a capacidade base de portas efemeras e 28232 portas contra requisito de 60000 portas; o mecanismo Axia amplia a capacidade por fator 3 via pool de portas reutilizaveis e keepalive.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| capacidade | portas efemeras | capacidade >= 1 inteiro | portas | 28232 |
| requisito | conexoes de saida | requisito >= 1 inteiro | portas | 60000 |
| fator | ampliacao Axia da capacidade | 2 <= fator <= 16 inteiro | fator | 3 |

### Equações e modelo

\[ capacidade_base = capacidade \]

\[ capacidade_axia = capacidade * fator \]

\[ cobertura_base = min(1, capacidade / requisito) \]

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

O mecanismo Axia aplica pool de portas reutilizaveis e keepalive, ampliando a capacidade portas efemeras por fator 3 e elevando a cobertura contra o requisito de conexoes de saida.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
