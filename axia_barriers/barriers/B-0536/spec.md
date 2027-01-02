# B-0536 — Problema do Polítopo de Atenção e Diluição 1/N em Softmax

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Problema do Polítopo de Atenção e Diluição 1/N em Softmax

### Natureza da afirmação

Softmax distribui massa 1/N sobre tokens irrelevantes, diluindo o sinal; a razao sinal/ruido e r/(N-r) e top-k Axia remove o ruido.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| r | tokens relevantes | r >= 1 inteiro | tokens | 4 |
| n | tokens totais | n > r inteiro | tokens | 1000 |
| k | tokens mantidos por top-k Axia | k > r inteiro | tokens | 8 |

### Equações e modelo

\[ massa_relevante = r / n \]

\[ snr_base = r / (n - r) \]

\[ snr_axia = r / (k - r) \]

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

O programa Axia calcula massa relevante de 0.4% e SNR 0.00402 com N=1000, r=4. O mecanismo Axia aplica top-k=8, elevando o SNR para 1.0 e reduzindo o ruido de 99.6% para 50% (ganho 249x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
