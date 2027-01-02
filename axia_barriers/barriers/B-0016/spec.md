# B-0016 — Barreira de Intensidade Aritmética em Batch-Size 1 (Inferência Local Limitada por Banda)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Intensidade Aritmética em Batch-Size 1 (Inferência Local Limitada por Banda)

### Natureza da afirmação

Com batch-size 1 cada token relê todos os pesos do modelo: a intensidade aritmética AI=FLOPs/byte fica abaixo do ridge point F/B, limitando a inferência pela banda de memória.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n_params_b | parâmetros do modelo | n_params_b > 0 | bilhões | 7 |
| bits | precisão dos pesos | bits > 0 | bits/peso | 16 |
| f_tflops | pico de cálculo | f_tflops > 0 | TFLOP/s | 20 |
| bw_gbps | banda efetiva de memória | bw_gbps > 0 | GB/s | 100 |
| batch | tamanho do lote | batch >= 1 inteiro | — | 32 |

### Equações e modelo

\[ bytes_token = n_params_b * 1000000000 * bits / 8 \]

\[ ops_token = 2 * n_params_b * 1000000000 \]

\[ ai = ops_token / (n_params_b * 1000000000 * bits / 8) \]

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

O programa Axia calcula AI=1 FLOP/byte no batch 1 contra ridge=200 FLOP/byte: utilização de apenas 0.5% do pico de 20 TFLOP/s, com 7.14 tokens/s limitados pela banda de 100 GB/s. O mecanismo Axia agrupa batch=32 reutilizando os pesos, elevando a AI 32x e a utilização para 16%, cortando a ociosidade de banda.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
