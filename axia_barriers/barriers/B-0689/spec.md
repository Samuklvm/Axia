# B-0689 — Contaminação e Saturação de Benchmarks

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Contaminação e Saturação de Benchmarks

### Natureza da afirmação

Contaminacao c infla a nota em c*inflacao; a descontaminacao Axia reduz a fracao contaminada por fator e elimina o superavaliacao.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| habilidade | habilidade real | 0 < habilidade < 1 | probabilidade | 0.6 |
| contaminacao | fracao contaminada base | 0 < contaminacao < 1 | fracao | 0.3 |
| inflacao | inflacao por fracao contaminada | inflacao > 0 | pontos | 1 |
| fator | reducao Axia da contaminacao | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ superavaliacao_base = contaminacao * inflacao \]

\[ superavaliacao_axia = contaminacao * inflacao / fator \]

\[ score_base = habilidade + contaminacao * inflacao \]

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

O programa Axia calcula superavaliacao 0.3 (score 0.9 com habilidade 0.6). A descontaminacao Axia reduz para 0.075 (score 0.675, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
