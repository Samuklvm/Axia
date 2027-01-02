# B-0714 — Viés do Estimador Straight-Through (STE) e Colapso de Modo em GANs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Viés do Estimador Straight-Through (STE) e Colapso de Modo em GANs

### Natureza da afirmação

O estimador straight-through com poucos niveis tem vies 1/(1+niveis); o estimador enviesado Axia eleva os niveis e reduz o vies.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| niveis_base | niveis do estimador base | niveis_base >= 1 inteiro | niveis | 4 |
| niveis_axia | niveis do estimador Axia | niveis_axia >= 1 inteiro | niveis | 64 |

### Equações e modelo

\[ vies_base = 1 / (1 + niveis_base) \]

\[ vies_axia = 1 / (1 + niveis_axia) \]

\[ razao_niveis = niveis_axia / niveis_base \]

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

O programa Axia calcula vies 0.2 com 4 niveis. O estimador Axia com 64 niveis reduz o vies para 0.01538 (ganho 13x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
