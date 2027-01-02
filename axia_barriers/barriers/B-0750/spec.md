# B-0750 — Overhead de Grau em Códigos Fountain / LT / Raptor

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Overhead de Grau em Códigos Fountain / LT / Raptor

### Natureza da afirmação

A perda de eficiencia de grau e 1/grau; a distribuicao de grau Axia multiplica o grau efetivo por fator e reduz pacotes extras.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| fonte | pacotes fonte | fonte >= 1 inteiro | pacotes | 10000 |
| grau | grau medio base | grau >= 1 inteiro | vizinhos | 8 |
| fator | ampliacao Axia do grau | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ perda_base = 1 / grau \]

\[ perda_axia = 1 / (grau * fator) \]

\[ pacotes_base = fonte * (1 + 1 / grau) \]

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

O programa Axia calcula perda 0.125 e 11250 pacotes para 10000 fonte e grau 8. A distribuicao Axia 4x reduz para 0.03125 e 10312.5 pacotes (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
