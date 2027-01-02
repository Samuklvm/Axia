# B-0675 — Decaimento por Densidade de Instruções Simultâneas

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Decaimento por Densidade de Instruções Simultâneas

### Natureza da afirmação

Muitas instrucoes simultaneas degradam a aderencia para 1/(1+density*N); o particionamento Axia reduz a densidade ativa por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| densidade | densidade base de instrucoes | densidade > 0 | 1/instrucao | 0.1 |
| instrucoes | instrucoes simultaneas | instrucoes >= 1 inteiro | instrucoes | 20 |
| fator | reducao Axia da densidade | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ aderencia_base = 1 / (1 + densidade * instrucoes) \]

\[ aderencia_axia = 1 / (1 + densidade * instrucoes / fator) \]

\[ carga_base = densidade * instrucoes \]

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

O programa Axia calcula aderencia 0.333 com densidade 0.1 e 20 instrucoes. O particionamento Axia reduz para 5 ativas: aderencia 0.667 (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
