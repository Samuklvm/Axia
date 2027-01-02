# B-0558 — Teto de Capacidade de Estado Recorrente Matricial (O(d^2) State Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Teto de Capacidade de Estado Recorrente Matricial (O(d^2) State Wall)

### Natureza da afirmação

O estado matricial recorrente ocupa d^2*bytes; fatorar em posto r reduz a memoria por d/r, cabendo no orcamento.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| d | dimensao do estado | d >= 1 inteiro | dim | 1024 |
| rank | posto da fatoracao Axia | rank >= 1 inteiro | rank | 16 |
| bytes | bytes por elemento | bytes > 0 | bytes | 4 |
| budget_mb | orcamento de estado | budget_mb > 0 | MiB | 4 |

### Equações e modelo

\[ mem_full_mb = d * d * bytes / 1048576 \]

\[ mem_lowrank_mb = d * rank * bytes / 1048576 \]

\[ overflow_full = (d * d * bytes / 1048576) / budget_mb \]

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

O programa Axia calcula estado completo de 4 MiB (1024x1024, 4 bytes), ocupando 100% do orcamento. A fatoracao de posto 16 do mecanismo Axia usa 0.0625 MiB (ganho 64x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
