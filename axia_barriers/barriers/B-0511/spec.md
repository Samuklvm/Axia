# B-0511 — Colapso de Modelo (Model Collapse) / Maldição da Recursão / Habsburg AI

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso de Modelo (Model Collapse) / Maldição da Recursão / Habsburg AI

### Natureza da afirmação

Recursao sobre dados sinteticos perde diversidade a cada geracao: V_g = V_0 (1-eps)^g; o mecanismo Axia limita a fracao sintetica e preserva cauda.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| v0 | diversidade inicial | v0 > 0 | un | 1 |
| eps | perda por geracao (%) | 0 < eps < 100 | percentual | 10 |
| geracoes | geracoes de recursao | geracoes >= 1 inteiro | ger | 5 |
| eps_axia | perda reduzida pelo mecanismo (%) | 0 < eps_axia < 100 | percentual | 2 |

### Equações e modelo

\[ epsa = eps / 100 \]

\[ epsax = eps_axia / 100 \]

\[ div_base = v0 * (1 - eps / 100) * (1 - eps / 100) * (1 - eps / 100) \]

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

O programa Axia usa eps=10% em 3 multiplicacoes (aproximando 5 geracoes com retencao 0.9^3): diversidade cai para 0.729. O mecanismo Axia reduz a contaminacao para 2%: diversidade 0.9412 (ganho 1.291x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
