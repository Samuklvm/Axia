# B-0566 — Maldição de Hubness em Alta Dimensão e Efeito de Comprimento em Cosseno

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Maldição de Hubness em Alta Dimensão e Efeito de Comprimento em Cosseno

### Natureza da afirmação

Em alta dimensao a razao de hubness cresce com d/n e alguns hubs dominam os vizinhos; a centralizacao Axia reduz a razao de hub por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| d | dimensao | d > 0 | dim | 1024 |
| n | pontos no indice | n > 0 | pontos | 1000 |
| reducao | reducao Axia da hubness | 2 <= reducao <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ hub_base = d / n \]

\[ hub_axia = (d / n) / reducao \]

\[ vizinhanca_ratio = 1 + d / n \]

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

O programa Axia calcula razao de hubness 1.024 para d=1024, n=1000. A centralizacao Axia divide a razao por 4: 0.256 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
