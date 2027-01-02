# B-0710 — Tradeoff Bitrate-Fidelidade em Tokenizadores RVQ de Áudio e Vídeo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Tradeoff Bitrate-Fidelidade em Tokenizadores RVQ de Áudio e Vídeo

### Natureza da afirmação

Fidelidade de codebook RVQ cresce com os niveis disponiveis: min(1, niveis/necessarios); o mecanismo Axia multiplica os niveis por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| niveis | niveis de quantizacao base | niveis >= 1 inteiro | niveis | 64 |
| necessarios | niveis necessarios para fidelidade total | necessarios >= 1 inteiro | niveis | 1024 |
| fator | ampliacao Axia dos niveis | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ fidelidade_base = min(1, niveis / necessarios) \]

\[ fidelidade_axia = min(1, niveis * fator / necessarios) \]

\[ niveis_axia = niveis * fator \]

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

O programa Axia calcula fidelidade 0.0625 com 64 de 1024 niveis. O codebook Axia 4x atinge 0.25 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
