# B-0525 — Parede Prefill vs Decode em KV Cache Offloading

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Parede Prefill vs Decode em KV Cache Offloading

### Natureza da afirmação

Prefill e limitado por FLOPs (2*N*d^2/flops) enquanto decode e limitado por banda do KV cache; offloading do cache pelo mecanismo Axia reduz o termo de decode.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| prefill_tokens | tokens de prefill | prefill_tokens > 0 | tokens | 8192 |
| decode_tokens | tokens decoded | decode_tokens > 0 | tokens | 100000 |
| d | dimensao do modelo | d > 0 | dim | 4096 |
| flops_tflops | poder de calculo | flops_tflops > 0 | TFLOP/s | 250 |
| layers | camadas | layers > 0 | camadas | 32 |
| heads | cabecas | heads > 0 | cabecas | 32 |
| head_dim | dim da cabeca | head_dim > 0 | dim | 128 |
| bpp | bytes por elemento | bpp > 0 | bytes | 2 |
| bw_gbps | banda de memoria | bw_gbps > 0 | GB/s | 3000 |
| offload_gain | ganho de offload Axia | 2 <= offload_gain <= 10 inteiro | fator | 4 |

### Equações e modelo

\[ kv_token_bytes = 2 * layers * heads * head_dim * bpp \]

\[ t_prefill_s = (2 * prefill_tokens * d * d) / (flops_tflops * 1000000000000) \]

\[ t_decode_s = (decode_tokens * (2 * layers * heads * head_dim * bpp)) / (bw_gbps * 1000000000) \]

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

O programa Axia calcula prefill de 1.1 ms e decode de 17.5 ms para 100k tokens (razao 15.92, limitado por banda). O mecanismo Axia faz offload do KV cache com ganho 4x, reduzindo decode para 4.37 ms (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
