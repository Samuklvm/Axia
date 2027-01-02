# B-0720 — Barreira de Espectralidade em Redes Coordenadas (SIREN)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Espectralidade em Redes Coordenadas (SIREN)

### Natureza da afirmação

Rede coordenada com ativacao periodica de frequencia f cobre min(1, f/alvo) do alvo; a frequencia Axia amplia a cobertura por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| frequencia | frequencia ativada base | frequencia >= 1 inteiro | Hz | 2 |
| alvo | frequencia alvo | alvo >= 1 inteiro | Hz | 16 |
| fator | ampliacao Axia da frequencia | 2 <= fator <= 16 inteiro | fator | 8 |

### Equações e modelo

\[ cobertura_base = min(1, frequencia / alvo) \]

\[ cobertura_axia = min(1, frequencia * fator / alvo) \]

\[ frequencia_axia = frequencia * fator \]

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

O programa Axia calcula cobertura 0.125 com frequencia 2 e alvo 16. A ativacao periodica Axia 8x cobre 1.0 (ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
