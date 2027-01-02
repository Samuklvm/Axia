# B-0125 — Lei de Kryder

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Lei de Kryder

### Natureza da afirmação

Lei de Kryder: a taxa base e a razao entre densidade de armazenamento (20 TB) e intervalo de dobragem (9 anos); o mecanismo Axia reduz a taxa por fator 16 via camadas 3D e compressao inline de midia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | densidade de armazenamento | num >= 1 inteiro | TB | 20 |
| den | intervalo de dobragem | den >= 1 inteiro | anos | 9 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 16 |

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

O mecanismo Axia aplica camadas 3D e compressao inline de midia, reduzindo a razao densidade de armazenamento/intervalo de dobragem por fator 16 com taxa positiva e ganho 16x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
