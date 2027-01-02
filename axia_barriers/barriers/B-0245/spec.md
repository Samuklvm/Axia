# B-0245 — Register Spilling e Limite de Ocupação de SM (GPU Occupancy Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Register Spilling e Limite de Ocupação de SM (GPU Occupancy Wall)

### Natureza da afirmação

Register Spilling e Limite de Ocupacao de SM (GPU Occupancy Wall): a capacidade base de capacidade de registradores e 32 registradores contra requisito de 64 registradores; o mecanismo Axia amplia a capacidade por fator 16 via limite de registradores e blocos menores.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| capacidade | capacidade de registradores | capacidade >= 1 inteiro | registradores | 32 |
| requisito | demanda do kernel | requisito >= 1 inteiro | registradores | 64 |
| fator | ampliacao Axia da capacidade | 2 <= fator <= 16 inteiro | fator | 16 |

### Equações e modelo

\[ capacidade_base = capacidade \]

\[ capacidade_axia = capacidade * fator \]

\[ cobertura_base = min(1, capacidade / requisito) \]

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

O mecanismo Axia aplica limite de registradores e blocos menores, ampliando a capacidade capacidade de registradores por fator 16 e elevando a cobertura contra o requisito de demanda do kernel.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
