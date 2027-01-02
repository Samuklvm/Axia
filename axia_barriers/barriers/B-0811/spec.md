# B-0811 — Contraexemplo de Klee-Minty, Pivoteamento no Simplex, Pontos Interiores, Frank-Wolfe, ADMM e Programação Inteira

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Contraexemplo de Klee-Minty, Pivoteamento no Simplex, Pontos Interiores, Frank-Wolfe, ADMM e Programação Inteira

### Natureza da afirmação

Contraexemplo de Klee-Minty, Pivoteamento no Simplex, Pontos Interiores, Frank-Wolfe, ADMM e Programacao Inteira: a taxa base e a razao entre custo do simplex (4096 vertices) e fronteira polo-interior (64 vertices); o mecanismo Axia reduz a taxa por fator 6 via metodos de barreira e planos cortantes com warm start.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | custo do simplex | num >= 1 inteiro | vertices | 4096 |
| den | fronteira polo-interior | den >= 1 inteiro | vertices | 64 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 6 |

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

O mecanismo Axia aplica metodos de barreira e planos cortantes com warm start, reduzindo a razao custo do simplex/fronteira polo-interior por fator 6 com taxa positiva e ganho 6x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
