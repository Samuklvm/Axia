# B-0647 — Barreira de Decodificação Autoregressiva (Memory-Bandwidth Bound Generation)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Decodificação Autoregressiva (Memory-Bandwidth Bound Generation)

### Natureza da afirmação

Decodificacao autoregressiva le todos os pesos por token: tokens/s = BW/(params*bytes); a quantizacao Axia reduz bytes e eleva a taxa.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| params | pesos do modelo | params >= 1 inteiro | parametros | 7000000000 |
| bytes | bytes por peso (FP16) | bytes >= 1 inteiro | bytes | 2 |
| largura_banda | largura de banda HBM | largura_banda >= 1 | bytes/s | 1000000000000 |
| fator | compressao Axia dos pesos | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ tokens_base = largura_banda / (params * bytes) \]

\[ tokens_axia = largura_banda / (params * bytes / fator) \]

\[ bytes_axia = bytes / fator \]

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

O programa Axia calcula 71.43 tokens/s para 7B pesos FP16 e banda 1 TB/s. A compressao Axia 4x eleva para 285.71 tokens/s (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
