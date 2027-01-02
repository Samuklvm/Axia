# B-0751 — Barreira de Deconvolução de Movimento (Motion Blur Zeros)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Deconvolução de Movimento (Motion Blur Zeros)

### Natureza da afirmação

Desfoque de movimento de comprimento L amplifica o ruido por L; o codigo de exposicao Axia reduz o comprimento efetivo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| comprimento | comprimento do borrao | comprimento >= 1 inteiro | pixels | 32 |
| ruido | ruido de aquisicao | ruido > 0 | intensidade | 0.01 |
| fator | reducao Axia do borrao | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ amplificacao_base = comprimento \]

\[ amplificacao_axia = comprimento / fator \]

\[ ruido_amplificado_base = ruido * comprimento \]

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

O programa Axia calcula amplificacao 32 (ruido 0.32) com comprimento 32. O codigo de exposicao Axia 4x reduz para 8 (ruido 0.08, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
