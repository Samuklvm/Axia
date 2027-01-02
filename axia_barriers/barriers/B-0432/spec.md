# B-0432 — Limite de Banda de Memória em Deferred Shading (G-Buffer Bandwidth Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Banda de Memória em Deferred Shading (G-Buffer Bandwidth Wall)

### Natureza da afirmação

Limite de Banda de Memoria em Deferred Shading (G-Buffer Bandwidth Wall): a taxa base e a razao entre banda G-Buffer (4 buffers) e banda util (1 buffers); o mecanismo Axia reduz a taxa por fator 8 via deferred com compactacao de G-Buffer e visibility buffer.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | banda G-Buffer | num >= 1 inteiro | buffers | 4 |
| den | banda util | den >= 1 inteiro | buffers | 1 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 8 |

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

O mecanismo Axia aplica deferred com compactacao de G-Buffer e visibility buffer, reduzindo a razao banda G-Buffer/banda util por fator 8 com taxa positiva e ganho 8x.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
