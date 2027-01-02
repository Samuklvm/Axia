# B-0630 — Instabilidade de Treinamento em Escala (Loss Spikes / Z-Loss)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Instabilidade de Treinamento em Escala (Loss Spikes / Z-Loss)

### Natureza da afirmação

Logits acima do limite L geram excesso (norm-L)/L e picos de perda; o Z-loss Axia limita a norma dos logits e reduz o excesso.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| norm | norma dos logits base | norm > 0 | un | 12 |
| limit | limite antes do pico | limit > 0 | un | 8 |
| norm_axia | norma com Z-loss Axia | norm_axia > 0 | un | 9 |

### Equações e modelo

\[ excesso_base = max(0, norm - limit) / limit \]

\[ excesso_axia = max(0, norm_axia - limit) / limit \]

\[ pico_base = norm / limit \]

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

O programa Axia calcula excesso 0.5 com norma 12 e limite 8 (razao 1.5). O Z-loss Axia com norma 9 reduz o excesso para 0.125 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
