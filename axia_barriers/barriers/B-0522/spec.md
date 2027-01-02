# B-0522 — Gargalo de KV Cache (KV Cache Memory Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de KV Cache (KV Cache Memory Wall)

### Natureza da afirmação

O KV cache cresce com 2*layers*heads*head_dim*seq*bpp; GQA agrupa cabecas KV e reduz o footprint pelo fator heads/kv_heads.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| layers | numero de camadas | layers >= 1 inteiro | camadas | 32 |
| heads | cabecas de atencao | heads >= 1 inteiro | cabecas | 32 |
| kv_heads | cabecas KV no GQA Axia | kv_heads >= 1 inteiro | cabecas | 8 |
| head_dim | dimensao por cabeca | head_dim >= 1 inteiro | dim | 128 |
| seq | comprimento do contexto | seq >= 1 inteiro | tokens | 8192 |
| bpp | bytes por elemento (FP16) | bpp > 0 | bytes | 2 |

### Equações e modelo

\[ kv_bytes = 2 * layers * heads * head_dim * seq * bpp \]

\[ kv_gib = 2 * layers * heads * head_dim * seq * bpp / 1073741824 \]

\[ kv_axia_gib = 2 * layers * kv_heads * head_dim * seq * bpp / 1073741824 \]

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

O programa Axia calcula KV cache de 32 GiB para 32 camadas, 32 cabecas, head_dim 128, seq 8192 em FP16. Com GQA de 8 cabecas KV, o cache cai para 8 GiB (economia 24 GiB, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
