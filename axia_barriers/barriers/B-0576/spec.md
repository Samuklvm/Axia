# B-0576 — Desvanecimento de Sinais em Cross-Attention de Memória Externa

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Desvanecimento de Sinais em Cross-Attention de Memória Externa

### Natureza da afirmação

Com N distratores o peso de atencao no token de memoria relevante cai para 1/(1+N*escala); o contraste Axia amplifica o logit por fator e recupera peso.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | numero de distratores | n >= 1 inteiro | distratores | 1000 |
| escala | forca dos distratores | escala > 0 | un | 1 |
| sharp | agudeza Axia | 2 <= sharp <= 32 inteiro | fator | 8 |

### Equações e modelo

\[ peso_base = 1 / (1 + n * escala) \]

\[ peso_axia = 1 / (1 + (n * escala) / sharp) \]

\[ massa_distratores = (n * escala) / (1 + n * escala) \]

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

O programa Axia calcula peso de atencao 0.000999 para 1000 distratores. A nitidez Axia 8x eleva o peso para 0.00794 (ganho 7.95x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
