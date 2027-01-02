# B-0721 — Explosão de Rigidez e Erro no Método Adjunto Reverso em Neural ODEs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Explosão de Rigidez e Erro no Método Adjunto Reverso em Neural ODEs

### Natureza da afirmação

Metodo adjunto reverso acumula erro passos*eps; o adjunto com checkpoints Axia reduz o erro por passo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| passos | passos do ODE | passos >= 1 inteiro | passos | 100 |
| eps | erro base por passo | eps > 0 | erro/passo | 0.01 |
| fator | reducao Axia do erro | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ erro_base = passos * eps \]

\[ erro_axia = passos * eps / fator \]

\[ eps_axia = eps / fator \]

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

O programa Axia calcula erro 1.0 em 100 passos com eps=0.01. O adjunto com checkpoints Axia reduz para 0.25 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
