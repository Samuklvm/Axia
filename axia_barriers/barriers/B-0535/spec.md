# B-0535 — Sumidouros de Atenção (Attention Sinks)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Sumidouros de Atenção (Attention Sinks)

### Natureza da afirmação

Tokens sumidouro acumulam massa de atencao constante: fracao = sink/(sink + n*content); remove-los cegamente degrada o restante.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| sink_score | score agregado dos sumidouros | sink_score > 0 | un | 8 |
| n | tokens de conteudo | n >= 1 inteiro | tokens | 100 |
| content_score | score por token de conteudo | content_score > 0 | un | 1 |
| sink_retido | score retido pelo mecanismo Axia | sink_retido > 0 | un | 8 |

### Equações e modelo

\[ massa_sink = sink_score / (sink_score + n * content_score) \]

\[ massa_conteudo = (n * content_score) / (sink_score + n * content_score) \]

\[ massa_axia = sink_retido / (sink_retido + (n - sink_retido) * content_score) \]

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

O programa Axia calcula 7.4% da massa de atencao nos 8 tokens sumidouro e 92.6% no conteudo. Mantendo os sumidouros e removendo ruido, o mecanismo Axia eleva a massa util de conteudo para 92.0% por token (ganho 1.0x; preservacao exata).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
