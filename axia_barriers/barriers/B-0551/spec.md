# B-0551 — Cegueira de Horizonte em Atenção de Janela Deslizante

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Cegueira de Horizonte em Atenção de Janela Deslizante

### Natureza da afirmação

Janela deslizante W cobre apenas min(1,W/C) do contexto; o mecanismo Axia combina janela com memoria global e amplia a cobertura por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| contexto | contexto total | contexto > 0 | tokens | 100000 |
| janela | janela local | janela > 0 | tokens | 4096 |
| escala | ampliacao Axia do alcance | 2 <= escala <= 32 inteiro | fator | 8 |

### Equações e modelo

\[ alcance_base = min(1, janela / contexto) \]

\[ alcance_axia = min(1, (janela * escala) / contexto) \]

\[ perdido_base = 1 - min(1, janela / contexto) \]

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

O programa Axia calcula alcance de 4.1% do contexto de 100k com janela 4096 (95.9% perdido). O mecanismo Axia amplia o alcance 8x via memoria global: cobertura 32.8% (ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
