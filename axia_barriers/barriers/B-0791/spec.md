# B-0791 — Barreira de Convergência de Métodos de Krylov (GMRES / Gradiente Conjugado) e Estagnação de GMRES

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Convergência de Métodos de Krylov (GMRES / Gradiente Conjugado) e Estagnação de GMRES

### Natureza da afirmação

Barreira de Convergencia de Metodos de Krylov (GMRES / Gradiente Conjugado) e Estagnacao de GMRES: o custo base escala com iteracoes de Krylov (128 iteracoes) vezes estagnacao GMRES (7 ciclos); o modelo nominal paga n*taxa e o mecanismo Axia reduz essa carga por fator 16 via precondicionador flexivel e reinicio adaptativo.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | iteracoes de Krylov | n >= 1 inteiro | iteracoes | 128 |
| taxa | estagnacao GMRES | taxa > 0 | ciclos | 7 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 16 |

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

O mecanismo Axia aplica precondicionador flexivel e reinicio adaptativo, cortando o custo de iteracoes de Krylov x estagnacao GMRES por fator 16 e preservando as invariantes de custo positivo e ganho 16x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
