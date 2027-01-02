# B-0655 — Saturação de Destilação de Conhecimento (Capacity Gap / Perda de Emergência / Estilo vs Raciocínio)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Saturação de Destilação de Conhecimento (Capacity Gap / Perda de Emergência / Estilo vs Raciocínio)

### Natureza da afirmação

A transferencia do professor satura na capacidade do aluno: cobertura = min(1, aluno/professor); o mecanismo Axia amplia a capacidade do aluno por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| professor | capacidade do professor | professor >= 1 inteiro | unidades | 100 |
| aluno | capacidade do aluno base | aluno >= 1 inteiro | unidades | 25 |
| fator | ampliacao Axia do aluno | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, aluno / professor) \]

\[ cobertura_axia = min(1, aluno * fator / professor) \]

\[ lacuna_base = 1 - min(1, aluno / professor) \]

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

O programa Axia calcula cobertura 0.25 com aluno 25 e professor 100. O aluno ampliado 4x Axia cobre 1.0 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
