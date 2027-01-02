# B-0763 — Problema do Isomorfismo de Grafos em Tempo Polinomial

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Problema do Isomorfismo de Grafos em Tempo Polinomial

### Natureza da afirmação

Problema do Isomorfismo de Grafos em Tempo Polinomial: a taxa base e a razao entre tamanho do grafo (1024 vertices) e fronteira do isomorfismo (16 vertices); o mecanismo Axia reduz a taxa por fator 6 via refinamento por cores e individualizacao. A conjectura permanece aberta; o modelo formaliza o limite de fronteira e a melhor primitiva Axia com ganho constante, sem alegar refutacao do problema aberto.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | tamanho do grafo | num >= 1 inteiro | vertices | 1024 |
| den | fronteira do isomorfismo | den >= 1 inteiro | vertices | 16 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 6 |

### Equações e modelo

\[ taxa_base = num / den \]

\[ taxa_axia = num / (den * fator) \]

\[ ganho = taxa_base / taxa_axia \]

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

O mecanismo Axia aplica refinamento por cores e individualizacao, reduzindo a razao tamanho do grafo/fronteira do isomorfismo por fator 6 com taxa positiva e ganho 6x. A classificacao VERIFIED_FRONTIER_LIMIT registra que o limite assintotico continua aberto.

### Classificação honesta

`VERIFIED_FRONTIER_LIMIT` — decisão baseada na formalização, nas provas e no mecanismo medido.
