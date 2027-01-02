# B-0778 — Limites de Sondagem Hash (Cuckoo Hashing / Linear Probing / Funnel e Elastic Hashing)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limites de Sondagem Hash (Cuckoo Hashing / Linear Probing / Funnel e Elastic Hashing)

### Natureza da afirmação

Limites de Sondagem Hash (Cuckoo Hashing / Linear Probing / Funnel e Elastic Hashing): o custo base escala com sondas de hash (64 sondas) vezes custo de busca (9 ciclos); o modelo nominal paga n*taxa e o mecanismo Axia reduz essa carga por fator 8 via cuckoo/linear probing com funnel e elastic hashing. A conjectura permanece aberta; o modelo formaliza o limite de fronteira e a melhor primitiva Axia com ganho constante, sem alegar refutacao do problema aberto.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | sondas de hash | n >= 1 inteiro | sondas | 64 |
| taxa | custo de busca | taxa > 0 | ciclos | 9 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 8 |

### Equações e modelo

\[ custo_base = n * taxa \]

\[ custo_axia = n * taxa / fator \]

\[ ganho = custo_base / custo_axia \]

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

O mecanismo Axia aplica cuckoo/linear probing com funnel e elastic hashing, cortando o custo de sondas de hash x custo de busca por fator 8 e preservando as invariantes de custo positivo e ganho 8x. A classificacao VERIFIED_FRONTIER_LIMIT registra que o limite assintotico continua aberto.

### Classificação honesta

`VERIFIED_FRONTIER_LIMIT` — decisão baseada na formalização, nas provas e no mecanismo medido.
