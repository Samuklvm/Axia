# B-0567 — Degradação de Precisão em Chunking de Documentos (Boundary Context Loss)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Degradação de Precisão em Chunking de Documentos (Boundary Context Loss)

### Natureza da afirmação

Cada fronteira de chunk descarta tokens de contexto; a fracao perdida e boundary/chunk e o overlap Axia reduz boundary por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| chunk | tokens por chunk | chunk > 0 | tokens | 512 |
| boundary | contexto perdido por fronteira | boundary > 0 | tokens | 32 |
| reducao | reducao Axia da borda | 2 <= reducao <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ perda_base = boundary / chunk \]

\[ perda_axia = (boundary / reducao) / chunk \]

\[ tokens_perdidos_base = boundary \]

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

O programa Axia calcula perda de 6.25% com chunk 512 e borda 32. O overlap Axia divide a borda por 4: perda 1.56% (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
