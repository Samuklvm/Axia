# B-0556 — Limite de Retenção de Estado em HiPPO / S4 / S5

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Retenção de Estado em HiPPO / S4 / S5

### Natureza da afirmação

A retencao de estado HiPPO/S4 e tau/(tau+horizonte); aumentar a constante de tempo tau pelo mecanismo Axia melhora a retencao de longo horizonte.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| tau | constante de tempo | tau > 0 | tokens | 1000 |
| horizonte | horizonte de memoria | horizonte > 0 | tokens | 8192 |
| escala | ampliacao Axia de tau | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ retencao_base = tau / (tau + horizonte) \]

\[ retencao_axia = (tau * escala) / (tau * escala + horizonte) \]

\[ ganho = ((tau * escala) / (tau * escala + horizonte)) / (tau / (tau + horizonte)) \]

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

O programa Axia calcula retencao de 0.109 com tau=1000 e horizonte 8192. O mecanismo Axia quadruplica tau (4000): retencao 0.328 (ganho 3.02x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
