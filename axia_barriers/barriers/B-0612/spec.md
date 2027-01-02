# B-0612 — Colapso de Roteamento e Load Imbalance em Mixture-of-Experts (MoE)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso de Roteamento e Load Imbalance em Mixture-of-Experts (MoE)

### Natureza da afirmação

Roteamento sem balanceamento concentra tokens em poucos especialistas: fator de desequilibrio = max_load/mean_load; o balanceamento Axia reduz a carga maxima por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| tokens | tokens por lote | tokens >= 1 inteiro | tokens | 4096 |
| especialistas | numero de especialistas | especialistas >= 1 inteiro | especialistas | 64 |
| top_k | especialistas ativos por token | top_k >= 1 inteiro | especialistas | 2 |
| desequilibrio | razao max/medio base | desequilibrio >= 1 | fator | 4 |
| reducao | reducao Axia do desequilibrio | 2 <= reducao <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ carga_media = tokens * top_k / especialistas \]

\[ max_load_base = (tokens * top_k / especialistas) * desequilibrio \]

\[ max_load_axia = (tokens * top_k / especialistas) * (1 + (desequilibrio - 1) / reducao) \]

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

O programa Axia calcula carga media 128 tokens por especialista e carga max 512 (desequilibrio 4x). O aux loss Axia reduz o excesso por 4: max 224 (ganho 2.286x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
