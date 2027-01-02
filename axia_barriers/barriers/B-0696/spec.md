# B-0696 — Matéria Escura, Divisão e Absorção de Características em SAEs e Efeito Hidra

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Matéria Escura, Divisão e Absorção de Características em SAEs e Efeito Hidra

### Natureza da afirmação

Features nao recuperadas pelo dicionario de tamanho D em H features formam materia escura: cobertura = min(1, D/H); o dicionario Axia amplia D por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| dicionario | tamanho do dicionario SAE | dicionario >= 1 inteiro | features | 4000 |
| ocultas | features ocultas reais | ocultas >= 1 inteiro | features | 10000 |
| fator | expansao Axia do dicionario | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, dicionario / ocultas) \]

\[ cobertura_axia = min(1, dicionario * fator / ocultas) \]

\[ materia_escura_base = 1 - min(1, dicionario / ocultas) \]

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

O programa Axia calcula cobertura 0.4 com D=4000 e H=10000 (materia escura 0.6). O dicionario Axia 4x cobre 1.0 e elimina a materia escura (ganho 2.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
