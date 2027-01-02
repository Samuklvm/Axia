# B-0574 — Limite de Fidelidade de Compressão de Contexto (ICAE / AutoCompressor / Soft Prompts / Gist Tokens)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Fidelidade de Compressão de Contexto (ICAE / AutoCompressor / Soft Prompts / Gist Tokens)

### Natureza da afirmação

Comprimir N tokens de contexto em B preserva a fracao B/N; gist tokens Axia ampliam a capacidade efetiva por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| original | contexto original | original > 0 | tokens | 100000 |
| budget | orcamento comprimido | budget > 0 | tokens | 10000 |
| expansao | ampliacao Axia por gist tokens | 2 <= expansao <= 8 inteiro | fator | 4 |

### Equações e modelo

\[ fidelidade_base = min(1, budget / original) \]

\[ fidelidade_axia = min(1, (budget * expansao) / original) \]

\[ compressao = original / budget \]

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

O programa Axia calcula fidelidade de 10% comprimindo 100k em 10k tokens. O mecanismo Axia com gist tokens 4x eleva a fidelidade para 40% (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
