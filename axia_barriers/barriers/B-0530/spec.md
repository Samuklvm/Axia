# B-0530 — Limite Inferior de Atenção Esparsa em Acesso Aleatório

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite Inferior de Atenção Esparsa em Acesso Aleatório

### Natureza da afirmação

Acesso aleatorio a chaves esparsas carrega linhas de cache inteiras: amplificacao = linha/valor e banda util = bruta/amplificacao; coerencia por blocos Axia elimina o desperdicio.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| linha_bytes | tamanho da linha de cache | linha_bytes > 0 | bytes | 64 |
| valor_bytes | bytes uteis por chave | valor_bytes > 0 | bytes | 4 |
| raw_gbps | banda bruta HBM | raw_gbps > 0 | GB/s | 3200 |
| nnz | acessos esparsos | nnz > 0 | acessos | 1000000000 |

### Equações e modelo

\[ amplificacao = linha_bytes / valor_bytes \]

\[ bw_util_gbps = raw_gbps / (linha_bytes / valor_bytes) \]

\[ tempo_s = nnz * (linha_bytes / valor_bytes) * valor_bytes / (raw_gbps * 1000000000) \]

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

O programa Axia calcula amplificacao de 16x (linha 64 B, valor 4 B): banda util de 200 GB/s dos 3200 GB/s e 4 ms para 1e9 acessos. O mecanismo Axia agrupa acessos em blocos contiguos, usando 3200 GB/s e 1.25 ms (ganho 16x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
