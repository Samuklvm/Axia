# B-0533 — Lost in the Middle (Perda no Meio do Contexto)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Lost in the Middle (Perda no Meio do Contexto)

### Natureza da afirmação

A recuperacao tem formato em U: alta nas bordas e baixa no meio; o modelo recall = low + amp*((pos - n/2)/(n/2))^2 captura a queda central.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | comprimento normalizado | n >= 2 inteiro | posicoes | 100 |
| pos | posicao do fato | 0 <= pos <= 100 | posicao | 50 |
| low | recall minimo no meio | low > 0 | decimos | 5 |
| amp | amplitude borda-meio | amp > 0 | decimos | 4 |

### Equações e modelo

\[ dist_rel = (pos - n / 2) / (n / 2) \]

\[ recall_base = (low + amp * ((pos - n / 2) / (n / 2)) * ((pos - n / 2) / (n / 2))) / 10 \]

\[ recall_meio = low / 10 \]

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

O programa Axia calcula recall de 0.5 no meio (pos 50) contra 0.9 nas bordas para low=0.5, amp=0.4. O mecanismo Axia com recuperacao intercalada eleva o meio para 0.7 (ganho 1.4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
