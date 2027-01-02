# B-0592 — Super-Weights em LLMs (Fragilidade de Pesos Únicos)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Super-Weights em LLMs (Fragilidade de Pesos Únicos)

### Natureza da afirmação

Poucos pesos criticos em P totais causam fragilidade k/P; a redundancia Axia distribui a funcao por fator e reduz a sensibilidade.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| criticos | pesos criticos | criticos >= 1 inteiro | pesos | 100 |
| total | pesos totais | total >= 1 inteiro | pesos | 1000000 |
| redundancia | redundancia Axia | 2 <= redundancia <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ fragilidade_base = criticos / total \]

\[ fragilidade_axia = (criticos / redundancia) / total \]

\[ sensibilidade_base = criticos \]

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

O programa Axia calcula fragilidade 0.0001 com 100 pesos criticos em 1M. A redundancia Axia 4x reduz a fragilidade para 0.000025 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
