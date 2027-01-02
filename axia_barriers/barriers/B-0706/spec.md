# B-0706 — Inconsistência Trans-Modal em Modelos Unificados

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Inconsistência Trans-Modal em Modelos Unificados

### Natureza da afirmação

Divergencia entre modalidades d limita a concordancia a 1/(1+d); a representacao compartilhada Axia reduz a divergencia por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| divergencia | divergencia base entre modalidades | divergencia > 0 | razao | 3 |
| fator | reducao Axia da divergencia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ concordancia_base = 1 / (1 + divergencia) \]

\[ concordancia_axia = 1 / (1 + divergencia / fator) \]

\[ divergencia_axia = divergencia / fator \]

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

O programa Axia calcula concordancia 0.25 com divergencia 3. A representacao Axia reduz a divergencia para 0.75: concordancia 0.571 (ganho 2.286x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
