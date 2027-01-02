# B-0700 — Explosão de Normas em Atenção Cruzada Multimodal

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Explosão de Normas em Atenção Cruzada Multimodal

### Natureza da afirmação

A norma cresce com taxa*camadas alem de 1; o QK-normalization Axia divide a taxa de crescimento por fator e limita a explosao.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| taxa | taxa de crescimento base | taxa > 0 | 1/camada | 0.2 |
| camadas | camadas de atencao cruzada | camadas >= 1 inteiro | camadas | 20 |
| fator | reducao Axia da taxa | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ norma_base = 1 + taxa * camadas \]

\[ norma_axia = 1 + taxa * camadas / fator \]

\[ excesso_base = taxa * camadas \]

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

O programa Axia calcula norma 5.0 com taxa 0.2 em 20 camadas. O QK-normalization Axia reduz para 2.0 (ganho 2.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
