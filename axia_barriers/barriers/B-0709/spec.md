# B-0709 — Aliasing e Parede de Memória em NeRF e 3D Gaussian Splatting

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Aliasing e Parede de Memória em NeRF e 3D Gaussian Splatting

### Natureza da afirmação

Gaussianas de 3DGS competem com o orcamento de memoria: capacidade = orcamento/bytes; a compressao Axia reduz bytes por fator e amplia a capacidade.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| orcamento | orcamento de memoria | orcamento >= 1 inteiro | MB | 128 |
| bytes_gauss | bytes por gaussiana | bytes_gauss >= 1 inteiro | bytes | 64 |
| gaussianas | gaussianas necessarias | gaussianas >= 1 inteiro | gaussianas | 4000000 |
| fator | compressao Axia das gaussianas | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ capacidade_base = orcamento * 1000000 / bytes_gauss \]

\[ capacidade_axia = orcamento * 1000000 * fator / bytes_gauss \]

\[ cobertura_base = min(1, (orcamento * 1000000 / bytes_gauss) / gaussianas) \]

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

O programa Axia calcula capacidade 2M gaussianas em 128 MB e cobertura 0.5 de 4M. A compressao Axia 4x eleva a capacidade para 8M e cobertura 1.0 (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
