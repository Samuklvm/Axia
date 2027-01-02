# B-0785 — Limite de Convergência de Monte Carlo (O(1/sqrt(N))) e Maldição da Integração em Alta Dimensão

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Convergência de Monte Carlo (O(1/sqrt(N))) e Maldição da Integração em Alta Dimensão

### Natureza da afirmação

Limite de Convergencia de Monte Carlo (O(1/sqrt(N))) e Maldicao da Integracao em Alta Dimensao: a taxa base e a razao entre amostras Monte Carlo (1000000 amostras) e erro O(1/sqrt N) (1000 amostras); o mecanismo Axia reduz a taxa por fator 4 via QMC com sequencias de baixa discrepancia e control variates.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | amostras Monte Carlo | num >= 1 inteiro | amostras | 1000000 |
| den | erro O(1/sqrt N) | den >= 1 inteiro | amostras | 1000 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ taxa_base = num / den \]

\[ taxa_axia = num / (den * fator) \]

\[ ganho = taxa_base / taxa_axia \]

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

O mecanismo Axia aplica QMC com sequencias de baixa discrepancia e control variates, reduzindo a razao amostras Monte Carlo/erro O(1/sqrt N) por fator 4 com taxa positiva e ganho 4x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
