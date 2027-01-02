# B-0701 — Alucinação por Prior Linguístico em VLMs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Alucinação por Prior Linguístico em VLMs

### Natureza da afirmação

Prior linguistico w compete com evidencia visual v: alucinacao = w/(w+v); o grounding Axia eleva a evidencia visual por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| prior | peso do prior linguistico | prior > 0 | peso | 4 |
| evidencia | peso da evidencia visual base | evidencia > 0 | peso | 1 |
| fator | amplificacao Axia da evidencia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ alucinacao_base = prior / (prior + evidencia) \]

\[ alucinacao_axia = prior / (prior + evidencia * fator) \]

\[ evidencia_axia = evidencia * fator \]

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

O programa Axia calcula alucinacao 0.8 com prior 4 e evidencia 1. O grounding Axia amplifica a evidencia 4x: alucinacao 0.5 (ganho 1.6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
