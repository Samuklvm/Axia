# B-0742 — Barreira de Compressão de Nuvens de Pontos 3D (Octree / V-PCC), Campos de Luz 4D e Malhas Planares

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Compressão de Nuvens de Pontos 3D (Octree / V-PCC), Campos de Luz 4D e Malhas Planares

### Natureza da afirmação

Pontos vezes bytes_por_ponto competem com o orcamento: cobertura = min(1, orcamento/(pontos*bytes_por_ponto)); a compactacao Axia divide bytes por ponto por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| pontos | pontos da nuvem 3D | pontos >= 1 inteiro | pontos | 10000000 |
| bytes_por_ponto | bytes por ponto base | bytes_por_ponto >= 1 inteiro | bytes | 16 |
| orcamento | orcamento de armazenamento | orcamento >= 1 inteiro | bytes | 64000000 |
| fator | compactacao Axia dos pontos | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ necessidade_base = pontos * bytes_por_ponto \]

\[ cobertura_base = min(1, orcamento / (pontos * bytes_por_ponto)) \]

\[ cobertura_axia = min(1, orcamento * fator / (pontos * bytes_por_ponto)) \]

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

O programa Axia calcula cobertura 0.4 com 10M de pontos de 16 bytes (160 MB) em 64 MB. A compactacao Axia 4x cobre 1.0 (ganho 2.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
