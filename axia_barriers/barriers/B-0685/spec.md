# B-0685 — Esquecimento de Alinhamento (Alignment Tax) e Alinhamento Superficial

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Esquecimento de Alinhamento (Alignment Tax) e Alinhamento Superficial

### Natureza da afirmação

Alinhamento consome parte da capacidade: retencao = 1-taxa; o mecanismo Axia reduz a taxa de alinhamento por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| taxa | taxa de alinhamento base | 0 < taxa < 1 | fracao | 0.2 |
| fator | reducao Axia da taxa | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ retencao_base = 1 - taxa \]

\[ retencao_axia = 1 - taxa / fator \]

\[ taxa_axia = taxa / fator \]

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

O programa Axia calcula retencao 0.8 com taxa 0.2. O alinhamento eficiente Axia reduz a taxa para 0.05: retencao 0.95 (ganho 1.1875x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
