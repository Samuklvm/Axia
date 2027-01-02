# B-0524 — Fragmentação de Blocos em PagedAttention

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Fragmentação de Blocos em PagedAttention

### Natureza da afirmação

Alocacao por blocos de B tokens desperdica em media B/2 por sequencia: taxa de fragmentacao = B/(2*seq); blocos menores Axia reduzem o desperdicio.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| seq | comprimento da sequencia | seq > 0 | tokens | 2048 |
| bloco | tamanho do bloco de pagina | bloco > 0 | tokens | 16 |
| bloco_axia | bloco reduzido Axia | bloco_axia > 0 | tokens | 4 |

### Equações e modelo

\[ alloc_base = seq + bloco / 2 \]

\[ frag_base = bloco / (2 * seq) \]

\[ alloc_axia = seq + bloco_axia / 2 \]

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

O programa Axia calcula fragmentacao interna de 0.39% (bloco 16, seq 2048), desperdicando 8 tokens por sequencia. O mecanismo Axia reduz o bloco para 4: fragmentacao 0.098% (ganho 4x, 2 tokens desperdicados).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
