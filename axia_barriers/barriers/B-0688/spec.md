# B-0688 — Interferência de Subespaços em Abliteration Multi-Direção (Capability Bleed)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Interferência de Subespaços em Abliteration Multi-Direção (Capability Bleed)

### Natureza da afirmação

Ablacao de direcoes sobrepostas causa sangramento de capacidade = sobreposicao*direcoes/dimensao; a ortogonalizacao Axia reduz por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| dimensao | dimensao do espaco | dimensao >= 1 inteiro | dim | 4096 |
| direcoes | direcoes ablacionadas | direcoes >= 1 inteiro | direcoes | 16 |
| sobreposicao | sobreposicao entre direcoes | sobreposicao > 0 | fracao | 0.5 |
| fator | ortogonalizacao Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ interferencia_base = sobreposicao * direcoes / dimensao \]

\[ interferencia_axia = sobreposicao * direcoes / (dimensao * fator) \]

\[ cobertura_direcoes = direcoes / dimensao \]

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

O programa Axia calcula interferencia 0.001953 com 16 direcoes em 4096 dimensoes. A ortogonalizacao Axia reduz para 0.000488 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
