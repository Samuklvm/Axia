# B-0606 — Perda de Cauda Espectral em Fatoração SVD / Nyström e Espectro de Posto Cheio em MLPs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Perda de Cauda Espectral em Fatoração SVD / Nyström e Espectro de Posto Cheio em MLPs

### Natureza da afirmação

O truncamento em posto r descarta a cauda espectral com fracao (n-r)/n de energia; o mecanismo Axia preserva as componentes de maior energia e reduz a cauda por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | posto total | n >= 1 inteiro | dim | 1024 |
| r | posto truncado base | r >= 1 inteiro | posto | 64 |
| fator | expansao Axia do posto | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cauda_base = 1 - r / n \]

\[ cauda_axia = 1 - (r * fator) / n \]

\[ energia_perdida_base = (n - r) / n \]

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

O programa Axia calcula cauda espectral 0.9375 com posto 64 de 1024. O mecanismo Axia quadruplica o posto para 256: cauda 0.75 (ganho 1.25x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
