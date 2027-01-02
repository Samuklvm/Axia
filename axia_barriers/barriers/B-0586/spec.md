# B-0586 — Limite de Expressividade TC^0 / FO(M) em Transformers de Profundidade Fixa

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Expressividade TC^0 / FO(M) em Transformers de Profundidade Fixa

### Natureza da afirmação

Transformers de profundidade fixa cobrem composicoes de ate d passos; para S passos seriais a cobertura e min(1,d/S); o CoT Axia desdobra passos por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| depth | profundidade fixa | depth >= 1 inteiro | camadas | 32 |
| steps | passos seriais necessarios | steps >= 1 inteiro | passos | 256 |
| unfold | desdobramento CoT Axia | 2 <= unfold <= 32 inteiro | fator | 8 |

### Equações e modelo

\[ cobertura_base = min(1, depth / steps) \]

\[ cobertura_axia = min(1, (depth * unfold) / steps) \]

\[ lacuna_base = 1 - min(1, depth / steps) \]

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

O programa Axia calcula cobertura de 12.5% para 32 camadas e 256 passos seriais. O CoT Axia desdobra 8x: cobertura 100% (ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
