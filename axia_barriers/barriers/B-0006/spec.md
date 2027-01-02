# B-0006 — Lei de Gustafson

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Lei de Gustafson

### Natureza da afirmação

A Lei de Gustafson modela o ganho de velocidade quando o problema cresce com o número de unidades de processamento: G(s,n)=s+n(1-s), onde s é a fração serial do tempo no processador de referência.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| s | fração serial normalizada | 0 < s < 1 | — | 0.1 |
| n | número de unidades paralelas | n >= 1 inteiro | — | 64 |
| s2 | fração serial após reestruturação Axia | 0 < s2 < 1 | — | 0.01 |

### Equações e modelo

\[ escalado = s + n * (1 - s) \]

\[ serial_norm = s / (s + n * (1 - s)) \]

\[ paralelo_norm = n * (1 - s) / (s + n * (1 - s)) \]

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

O programa Axia soma n parcelas paralelas (1-s) ao termo serial s em um laço de 64 passos, reproduzindo G=6.7 para s=0.1,n=64 e confirmando que serial_norm+paralelo_norm=1. O mecanismo Axia reduz a fração serial normalizada de s=0.1 para s2=0.01 por reestruturação, elevando o ganho de 6.7 para 63.37.

### Laço de verificação

O laço de 64 iterações adiciona (1-s) por passo ao estado inicial s, totalizando exatamente s+n(1-s).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
