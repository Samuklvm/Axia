# B-0752 — Problema da Abertura em Estimação de Fluxo Óptico

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Problema da Abertura em Estimação de Fluxo Óptico

### Natureza da afirmação

Tensor de estrutura com anisotropia razao tem condicao 1+razao e erro (razao-1)/(razao+1); a regularizacao Axia divide a anisotropia por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| razao | razao entre autovalores base | razao > 1 | razao | 16 |
| fator | reducao Axia da anisotropia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ condicao_base = 1 + razao \]

\[ condicao_axia = 1 + razao / fator \]

\[ erro_base = (razao - 1) / (razao + 1) \]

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

O programa Axia calcula condicao 17 e erro 0.882 com anisotropia 16. A regularizacao Axia 4x reduz a anisotropia para 4: condicao 5 e erro 0.6 (ganho 1.471x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
