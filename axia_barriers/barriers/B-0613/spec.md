# B-0613 — Instabilidade de Router Flip em MoE Quantizado

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Instabilidade de Router Flip em MoE Quantizado

### Natureza da afirmação

Quantizar o roteador MoE cria empates que trocam o especialista escolhido: taxa de flip = margem/niveis; o roteador em precisao Axia reduz a taxa por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| margem | margem entre top-2 logits | margem > 0 | un | 8 |
| niveis_base | niveis do roteador base | niveis_base > 0 | niveis | 16 |
| niveis_axia | niveis do roteador Axia | niveis_axia > 0 | niveis | 256 |

### Equações e modelo

\[ flip_base = margem / niveis_base \]

\[ flip_axia = margem / niveis_axia \]

\[ razao_precisao = niveis_axia / niveis_base \]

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

O programa Axia calcula taxa de flip 0.5 com margem 8 e 16 niveis. O roteador Axia com 256 niveis reduz a taxa para 0.03125 (ganho 16x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
