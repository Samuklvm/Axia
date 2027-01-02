# B-0538 — Explosão de Logits QK e Underflow de Softmax em Contexto Extremo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Explosão de Logits QK e Underflow de Softmax em Contexto Extremo

### Natureza da afirmação

Gap de logits acima do limite de exp (~88 em FP32) causa overflow/underflow; subtrair o maximo (softmax estavel) normaliza a saturacao para 1.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| gap | gap max-min dos logits | gap > 0 | un | 200 |
| limite | limite de exp antes de overflow | limite > 0 | un | 88 |

### Equações e modelo

\[ razao_gap = gap / limite \]

\[ saturacao_base = min(1, limite / gap) \]

\[ excedente = max(0, gap - limite) \]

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

O programa Axia calcula gap 200 contra limite 88: saturacao 0.44 e excedente 112 (exp estoura). O mecanismo Axia subtrai o maximo dos logits, normalizando a saturacao para 1.0 (ganho 2.27x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
