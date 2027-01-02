# B-0704 — Falha de Raciocínio Espacial 3D (BlindTest) e Barreira de Contagem Visual (Subitizing Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Falha de Raciocínio Espacial 3D (BlindTest) e Barreira de Contagem Visual (Subitizing Wall)

### Natureza da afirmação

Contagem visual sem contagem serial satura no limite subitizing k: acuracia = min(1, k/n); o scratchpad de contagem Axia amplia k por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| itens | itens para contar | itens >= 1 inteiro | itens | 20 |
| limite | limite de subitizing base | limite >= 1 inteiro | itens | 4 |
| fator | ampliacao Axia do limite | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ acuracia_base = min(1, limite / itens) \]

\[ acuracia_axia = min(1, limite * fator / itens) \]

\[ limite_axia = limite * fator \]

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

O programa Axia calcula acuracia 0.2 para 20 itens com limite 4. O scratchpad Axia amplia o limite 4x: acuracia 0.8 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
