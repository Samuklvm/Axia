# B-0600 — Sombreamento de Outliers em Microscaling (MXFP4 / MXFP6 Block Shadowing)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Sombreamento de Outliers em Microscaling (MXFP4 / MXFP6 Block Shadowing)

### Natureza da afirmação

Em blocos de tamanho B, um outlier forca o escala do bloco e sombreia os outros B-1 valores: fracao sombreada (B-1)/B; o bloco menor Axia reduz o sombreamento.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| bloco | valores por bloco base | bloco >= 1 inteiro | valores | 32 |
| bloco_axia | valores por bloco Axia | bloco_axia >= 1 inteiro | valores | 8 |

### Equações e modelo

\[ shadow_base = (bloco - 1) / bloco \]

\[ shadow_axia = (bloco_axia - 1) / bloco_axia \]

\[ valores_sombreados_base = bloco - 1 \]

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

O programa Axia calcula sombreamento de 0.96875 em bloco 32 (31 valores sombreados). O bloco Axia 8 reduz o sombreamento para 0.875 (ganho 1.107x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
