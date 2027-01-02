# B-0272 — Sobrecarga de Protocolo RDMA por Exaustão de Cache de QPs na NIC

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Sobrecarga de Protocolo RDMA por Exaustão de Cache de QPs na NIC

### Natureza da afirmação

Sobrecarga de Protocolo RDMA por Exaustao de Cache de QPs na NIC: a capacidade base de cache de QPs e 256 QPs contra requisito de 2048 QPs; o mecanismo Axia amplia a capacidade por fator 8 via cache de contexto escalavel e virtualizacao de QP.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| capacidade | cache de QPs | capacidade >= 1 inteiro | QPs | 256 |
| requisito | QPs ativos | requisito >= 1 inteiro | QPs | 2048 |
| fator | ampliacao Axia da capacidade | 2 <= fator <= 16 inteiro | fator | 8 |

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

O mecanismo Axia aplica cache de contexto escalavel e virtualizacao de QP, ampliando a capacidade cache de QPs por fator 8 e elevando a cobertura contra o requisito de QPs ativos.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
