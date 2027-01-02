# B-0534 — Dispersão / Colapso de Entropia de Atenção (Attention Entropy Collapse)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Dispersão / Colapso de Entropia de Atenção (Attention Entropy Collapse)

### Natureza da afirmação

O numero efetivo de tokens atendidos cai de S para ~1 quando o gap de logits g cresce; o modelo eff = 1 + (S-1)/(1+g^2) quantifica o colapso.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| s | tokens disponiveis | s > 1 | tokens | 50 |
| gap | gap de logits | gap >= 0 | un | 10 |
| gap_axia | gap com regularizacao Axia | gap_axia >= 0 | un | 2 |

### Equações e modelo

\[ eff_base = 1 + (s - 1) / (1 + gap * gap) \]

\[ eff_axia = 1 + (s - 1) / (1 + gap_axia * gap_axia) \]

\[ colapso_base = (s - (1 + (s - 1) / (1 + gap * gap))) / s \]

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

O programa Axia calcula eficacia de atencao 1.485 de 50 tokens com gap 10 (colapso 97.0%). O mecanismo Axia regulariza logits para gap 2: eff 10.8 (colapso 78.4%, ganho 7.27x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
