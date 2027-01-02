# B-0738 — Aproximação de Gramática Mínima, Construção em Fluxo Contínuo e Limite de Re-Pair

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Aproximação de Gramática Mínima, Construção em Fluxo Contínuo e Limite de Re-Pair

### Natureza da afirmação

A gramatica com regras regras e alcance simbolos cobre min(1, regras*alcance/simbolos); as regras compostas Axia multiplicam a cobertura por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| regras | regras de gramatica base | regras >= 1 inteiro | regras | 5000 |
| alcance | simbolos cobertos por regra | alcance >= 1 inteiro | simbolos | 8 |
| simbolos | simbolos do texto | simbolos >= 1 inteiro | simbolos | 1000000 |
| fator | ampliacao Axia do alcance | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, regras * alcance / simbolos) \]

\[ cobertura_axia = min(1, regras * alcance * fator / simbolos) \]

\[ regras_axia = regras * fator \]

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

O programa Axia calcula cobertura 0.04 com 5000 regras de alcance 8 em 1M de simbolos. As regras compostas Axia 4x cobrem 0.16 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
