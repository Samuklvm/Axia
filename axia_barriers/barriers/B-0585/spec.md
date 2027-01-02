# B-0585 — Diluição de Gradiente em Contexto Longo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Diluição de Gradiente em Contexto Longo

### Natureza da afirmação

O gradiente que atravessa L tokens dilui como 1/(1+lam*L); o escalonamento residual Axia reduz lam por fator e preserva o sinal.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| lam | taxa de diluicao | lam > 0 | 1/token | 1 |
| comprimento | comprimento do contexto | comprimento > 0 | tokens | 1000 |
| escala | escala residual Axia | 2 <= escala <= 32 inteiro | fator | 8 |

### Equações e modelo

\[ grad_base = 1 / (1 + lam * comprimento) \]

\[ grad_axia = 1 / (1 + (lam / escala) * comprimento) \]

\[ atenuacao = lam * comprimento \]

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

O programa Axia calcula gradiente 0.000999 apos 1000 tokens com lam=1. O escalonamento residual Axia divide lam por 8: gradiente 0.00794 (ganho 7.95x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
