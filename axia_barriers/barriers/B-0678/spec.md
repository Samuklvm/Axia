# B-0678 — Injeção Direta e Indireta de Prompt e Conflito System vs User

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Injeção Direta e Indireta de Prompt e Conflito System vs User

### Natureza da afirmação

Forca de ataque a domina a disputa system vs user: sucesso = a/(1+a); o isolamento de instrucoes Axia divide a forca por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ataque | forca do ataque base | ataque > 0 | forca | 4 |
| fator | reducao Axia do ataque | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ sucesso_base = ataque / (1 + ataque) \]

\[ sucesso_axia = (ataque / fator) / (1 + ataque / fator) \]

\[ ataque_axia = ataque / fator \]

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

O programa Axia calcula sucesso de injecao 0.8 com forca 4. O isolamento Axia reduz a forca para 1: sucesso 0.5 (ganho 1.6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
