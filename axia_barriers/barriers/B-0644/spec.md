# B-0644 — Bolha de Memória de Estados do Otimizador (AdamW 12–16 B/Parâmetro)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Bolha de Memória de Estados do Otimizador (AdamW 12–16 B/Parâmetro)

### Natureza da afirmação

AdamW guarda 16 bytes por parametro para estados do otimizador; o otimizador de baixa precisao Axia comprime por fator e reduz a memoria.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| params | numero de parametros | params >= 1 inteiro | parametros | 1000000000 |
| bytes | bytes por parametro no AdamW | bytes >= 1 inteiro | bytes | 16 |
| compactacao | compressao Axia dos estados | 2 <= compactacao <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ memoria_base_gb = params * bytes / 1000000000 \]

\[ memoria_axia_gb = params * bytes / (1000000000 * compactacao) \]

\[ economia_gb = params * bytes / 1000000000 - params * bytes / (1000000000 * compactacao) \]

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

O programa Axia calcula 16 GB de estados AdamW para 1B parametros. O otimizador compactado Axia usa 4 GB (economia 12 GB, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
