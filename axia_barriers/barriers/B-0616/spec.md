# B-0616 — Arrependimento de Roteamento Top-1 / Top-2 em MoE Esparso

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Arrependimento de Roteamento Top-1 / Top-2 em MoE Esparso

### Natureza da afirmação

O roteador top-1 erra a escolha do especialista com probabilidade 1-p: regret = (1-p)*gap; o roteador top-2 Axia eleva p e reduz o regret.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| p | acerto do top-1 | 0 < p < 1 | probabilidade | 0.8 |
| p_axia | acerto do roteador Axia | 0 < p_axia <= 1 | probabilidade | 0.95 |
| gap | lacuna de recompensa | gap > 0 | un | 1 |

### Equações e modelo

\[ regret_base = (1 - p) * gap \]

\[ regret_axia = (1 - p_axia) * gap \]

\[ erro_roteamento = 1 - p \]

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

O programa Axia calcula regret 0.2 com p=0.8 e gap 1. O roteador Axia com p=0.95 reduz o regret para 0.05 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
