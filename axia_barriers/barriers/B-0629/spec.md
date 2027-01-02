# B-0629 — Fome de Gradiente (Gradient Starvation), Co-Adaptação e Shattered Gradients

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Fome de Gradiente (Gradient Starvation), Co-Adaptação e Shattered Gradients

### Natureza da afirmação

Gradientes assemelhados a ruido perdem correlacao com a largura: SNR = 1/(1+shatter*width); a ativacao suave Axia reduz shatter e recupera o sinal.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| shatter | taxa de fragmentacao base | shatter > 0 | 1/unidade | 0.1 |
| width | largura da camada | width >= 1 inteiro | unidades | 100 |
| shatter_axia | taxa Axia | shatter_axia > 0 | 1/unidade | 0.01 |

### Equações e modelo

\[ snr_base = 1 / (1 + shatter * width) \]

\[ snr_axia = 1 / (1 + shatter_axia * width) \]

\[ ruido_base = shatter * width \]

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

O programa Axia calcula SNR 0.0909 com shatter 0.1 e largura 100. A ativacao suave Axia reduz shatter para 0.01: SNR 0.5 (ganho 5.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
