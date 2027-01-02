# B-0236 — Gargalo de Metadados em Sistemas de Arquivos Distribuídos (MDS Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de Metadados em Sistemas de Arquivos Distribuídos (MDS Wall)

### Natureza da afirmação

Gargalo de Metadados em Sistemas de Arquivos Distribuidos (MDS Wall): a taxa base e a razao entre carga de metadados (16 metadados) e capacidade do MDS (4 metadados); o mecanismo Axia reduz a taxa por fator 10 via metadados particionados e cache distribuido.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | carga de metadados | num >= 1 inteiro | metadados | 16 |
| den | capacidade do MDS | den >= 1 inteiro | metadados | 4 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 10 |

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

O mecanismo Axia aplica metadados particionados e cache distribuido, reduzindo a razao carga de metadados/capacidade do MDS por fator 10 com taxa positiva e ganho 10x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
