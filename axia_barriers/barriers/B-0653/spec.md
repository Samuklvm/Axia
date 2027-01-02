# B-0653 — Problema da Multimodalidade em Geração Paralela Não-Autoregressiva

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Problema da Multimodalidade em Geração Paralela Não-Autoregressiva

### Natureza da afirmação

Geracao paralela independente acumula inconsistencia por token: coerencia = 1/(1+gap*T); o acoplamento Axia reduz gap e eleva a coerencia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| gap | inconsistencia por token base | gap > 0 | taxa | 0.1 |
| length | comprimento da sequencia | length >= 1 inteiro | tokens | 20 |
| gap_axia | inconsistencia Axia | gap_axia > 0 | taxa | 0.02 |

### Equações e modelo

\[ coerencia_base = 1 / (1 + gap * length) \]

\[ coerencia_axia = 1 / (1 + gap_axia * length) \]

\[ erro_base = gap * length \]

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

O programa Axia calcula coerencia 0.333 com gap 0.1 e 20 tokens. O acoplamento Axia gap=0.02 eleva para 0.714 (ganho 2.143x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
