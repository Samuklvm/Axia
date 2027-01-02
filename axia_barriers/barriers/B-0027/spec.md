# B-0027 — Imposto de Emulação em Software de AVX-512 / AMX / VNNI / BF16 / FP8

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Imposto de Emulação em Software de AVX-512 / AMX / VNNI / BF16 / FP8

### Natureza da afirmação

Sem unidades nativas AVX-512/AMX, instruções largas são emuladas por sequências de SIMD de 128 bits: a taxa cai para largura_emulada/instruções_por_operação.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| native_lanes | largura vetorial nativa (AVX-512) | native_lanes > 0 | bits | 512 |
| emul_lanes | largura de emulação SSE/NEON | emul_lanes > 0 | bits | 128 |
| overhead_ops | instruções por operação emulada | overhead_ops > 0 | instruções/op | 3.5 |
| amx_ops | capacidade da matriz AMX | amx_ops > 0 | MACs/ciclo | 1024 |

### Equações e modelo

\[ ops_emul = emul_lanes / overhead_ops \]

\[ ops_native = native_lanes * 1 \]

\[ ops_amx = amx_ops * 1 \]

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

O programa Axia calcula 36.57 ops/ciclo emuladas contra 512 nativas: perda de 92.86% e razão de 14x; AMX entrega 1024 MACs/ciclo. O mecanismo Axia compila para instruções nativas AVX-512 e tiles AMX, recuperando 14x sobre a emulação e 28x com AMX.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
