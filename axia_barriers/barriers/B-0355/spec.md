# B-0355 — Explosão de Tempo de Compilação de Templates e Borrow Checking

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Explosão de Tempo de Compilação de Templates e Borrow Checking

### Natureza da afirmação

Explosao de Tempo de Compilacao de Templates e Borrow Checking: o custo base escala com instanciacoes de template (64 instanciacoes) vezes tempo de compilacao (10 segundos); o modelo nominal paga n*taxa e o mecanismo Axia reduz essa carga por fator 5 via modulos e compilacao incremental de templates.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | instanciacoes de template | n >= 1 inteiro | instanciacoes | 64 |
| taxa | tempo de compilacao | taxa > 0 | segundos | 10 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 5 |

### Equações e modelo

\[ custo_base = n * taxa \]

\[ custo_axia = n * taxa / fator \]

\[ ganho = custo_base / custo_axia \]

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

O mecanismo Axia aplica modulos e compilacao incremental de templates, cortando o custo de instanciacoes de template x tempo de compilacao por fator 5 e preservando as invariantes de custo positivo e ganho 5x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
