# B-0529 — Acúmulo de Erro Numérico em FlashAttention FP8 / INT8

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Acúmulo de Erro Numérico em FlashAttention FP8 / INT8

### Natureza da afirmação

A acumulacao em blocos de tamanho B multiplica o erro de unidade u por B: erro = (N/B)*B*u = N*u; reduzir u com FP16/BF16 no acumulador Axia corta o erro.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | comprimento | n >= 1 inteiro | tokens | 4096 |
| bloco | tamanho do bloco | bloco >= 1 inteiro | tokens | 128 |
| niveis_fp8 | niveis FP8 (u=1/256) | niveis_fp8 > 0 | niveis | 256 |
| niveis_fp16 | niveis FP16 (u=1/4096) | niveis_fp16 > 0 | niveis | 4096 |

### Equações e modelo

\[ blocos = n / bloco \]

\[ erro_fp8 = n / niveis_fp8 \]

\[ erro_fp16 = n / niveis_fp16 \]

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

O programa Axia calcula 32 blocos e erro acumulado FP8 de 16.0 contra 1.0 em FP16 (razao 16x). O mecanismo Axia acumula em FP16/BF16 com tiles, reduzindo o erro para 1.0 (ganho 16x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
