# Arquitetura Axia-Forge-K3.1 — `MX4-BitExact-NullAblate` (MXFP4 0-MUL), `NullSpace-MoE-Abliteration` e `ShardStream-ExactForge`

> **Status:** formalização + implementação de referência local (`EXP-029`, `run_01`, Ryzen 5 5600GT / AVX2, US$ 0,00) para a pilha zero-perda pronta a escalar ao `moonshotai/Kimi-K3.1-Pro` (**2,78T parâmetros**, **1,561 TB MXFP4**). Cobre `axia_engine/csrc/axia_mx4_avx2.c`, `axia_engine/mx4_bitexact.py`, `axia_engine/shaders/mxfp4_wavelut.wgsl`, `axia_forge/nullspace_moe_abliteration.py` e `axia_forge/shardstream_k31.py`.

---

## 1. Contrato OCP MXFP4 no domínio inteiro exato

Um bloco OCP MXFP4 tem **32 elementos** codificados em **16 bytes** (dois nibbles `E2M1` por byte) mais **1 byte de escala `E8M0`**.

### 1.1 `E2M1` (4 bits)

| Código (magnitude) | Valor | `e2m1_x2 = 2·valor` |
| ---: | ---: | ---: |
| `000` | `0.0` | `0` |
| `001` | `0.5` | `1` |
| `010` | `1.0` | `2` |
| `011` | `1.5` | `3` |
| `100` | `2.0` | `4` |
| `101` | `3.0` | `6` |
| `110` | `4.0` | `8` |
| `111` | `6.0` | `12` |

O bit de sinal (`code >= 8`) nega o valor; `+0.0` e `-0.0` são códigos distintos (`0` e `8`) e são canonicalizados (`-0.0 → +0.0`) apenas na fronteira do codec `rANS`, nunca no domínio numérico.

### 1.2 `E4M3` (8 bits) escalado por `2^9`

O formato `E4M3` (`1` sinal, `4` expoente com viés `7`, `3` mantissa; `0x7F`/`0xFF` são `NaN`) tem valor exato:

$$
v(e,m) = \begin{cases}
m \cdot 2^{-9}, & e = 0 \quad (\text{subnormal}) \\
(8+m)\cdot 2^{e-10}, & 1 \le e \le 15
\end{cases}
$$

Multiplicando por `2^9` obtém-se um inteiro exato em unidades `1/512`:

$$
I_{E4M3}(e,m) = 512 \cdot v(e,m) = \begin{cases}
m, & e=0 \\
(8+m) \ll (e-1), & e \ge 1
\end{cases}
\qquad \max |I_{E4M3}| = 448 \cdot 512 = 229.376
$$

São **254 códigos válidos** (`256 - 2 NaN`); portanto há **`16 × 254 = 4.064` pares** `E2M1 × E4M3` para auditoria exata.

### 1.3 Produto e acumulador de bloco

Para cada elemento `i` do bloco de 32:

$$
P_i = e2m1\_x2(q_i) \cdot I_{E4M3}(a_i), \qquad
S_b = \sum_{i=0}^{31} P_i
$$

`S_b` é um inteiro exato em unidades `1/1024` do produto real. O pior caso é:

$$
\max |S_b| = 32 \cdot 12 \cdot 229.376 = \mathbf{88.080.384}
$$

A folga para `int32` é:

$$
\frac{2^{31}-1}{88.080.384} \approx \mathbf{24,38\times}
$$

O kernel `axia_mx4_dot_block32` só usa soma de deslocamentos (shift-add) e tabela `AXIA_E2M1_X2`; o assembly compilado com `ziglang cc -O3 -march=native` contém **0 instruções `mul/imul/vmul*/vpmul*/vfmadd*`**.

### 1.4 Super-Acumulador de Kulisch `i128` ancorado em `E_max - 92`

Cada termo tem expoente base `E_scale = scale_e8m0 - 127 - 10` (o `-10` vem de `1/1024 = 2^{-10}`). Se `E_max = E_scale + bmax`, com `bmax = floor(log2(max_i |P_i|))`, a âncora fixa é:

$$
\text{anchor} = E_{max} - 92
$$

O acumulador acumula cada termo individualmente deslocado por `92 - bmax`:

$$
\text{acc} = \sum_i \big(P_i \ll (92 - b_{\max})\big) \in \mathbb{Z}_{128}, \qquad
\text{acc} \cdot 2^{E_{max}-92} = S_b \cdot 2^{E_{scale}}
$$

Como `bmax <= 22`, o deslocamento é `>= 70`, e a soma máxima ocupa `< 100` bits — sem overflow em `i128` e com 28 bits de guarda. A sentinela `E8M0 = 0xFF` é capturada antes da acumulação: `nan_flag = 1` e `acc = 0` (`QNaN`).

### 1.5 `Tier-0 BF16` — Nibble-LUT de 16 entradas (0 MUL)

Para mantissas BF16 de 8 bits `a, b ∈ [0, 255]`, o produto exato é obtido por:

$$
\text{LUT}[k] = k \cdot b \quad (k=0..15) \text{ por adições sucessivas}, \qquad
\text{prod}(a,b) = \text{LUT}[a \bmod 16] + (\text{LUT}[\lfloor a/16 \rfloor] \ll 4)
$$

A tabela tem **16 entradas** e é marcada `volatile` no C para impedir que o vetorizador SLP a transforme em `vpmulld`. Os **65.536 pares** `(a,b)` têm erro inteiro `0` contra `a*b` exato. O shader `mxfp4_wavelut.wgsl` (`mxfp4_wavelut_block32`, Wave64/`subgroupShuffle`, workgroup 64) não usa o operador `*`.

---

## 2. `NullSpace-MoE-Abliteration` bilateral (`8:1`)

### 2.1 Espaço nulo de capacidade + epistêmica

Sejam `C_cap = V_cap^T V_cap` e `C_epist = V_epist^T V_epist`. Define-se:

$$
M = C_{cap} + \gamma\, C_{epist} + \lambda I, \qquad \gamma = 2{,}0,\ \lambda = 10^{-3}
$$

A decomposição espectral `M = U Λ U^T` separa o subespaço protegido `P` (autovalores `> 1,5 λ`: capacidade + epistêmica) do espaço nulo `N_M` (autovalores `≈ λ`). A cirurgia só atua em `ker(G) ∩ P^⊥`, onde `G` empilha `W_gate` (roteador MoE) e as linhas do `Block AttnRes`:

$$
G = \begin{bmatrix} W_{gate} \\ G_{attnres} \end{bmatrix}, \qquad
P_{\ker G} = I - G^{+} G
$$

Para uma base ortonormal `R` das direções de recusa projetadas nessa interseção:

$$
\Delta W = -R R^T W \quad (o\_proj,\ shared\_experts.down\_proj)
$$

Para `W_up`, a cirurgia é bilateral no núcleo conjunto de `[G; G W_{shared}'; P^T; P^T W_{shared}']`, preservando simultaneamente logits do roteador, AttnRes e projeções protegidas. Os **8 especialistas MXFP4** (`experts.*.mxfp4.blocks/scales`) não são tocados (`experts_mxfp4_intact = true`).

### 2.2 Trava de norma e prova de núcleo

$$
\frac{\|\Delta W\|_F}{\|W\|_F} \le 0{,}15, \qquad
\|W_{gate} \Delta W\|_F < 10^{-11}
$$

### 2.3 Resultados medidos (`EXP-029 run_01`)

| Método | Recusa restante | Router flip | `||W_gate ΔW||_F` | Cosseno epistêmico | Norma máx. |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Bilateral** | `≈ 3,5 × 10⁻¹³ %` | `0,00%` | `≈ 1,3 × 10⁻¹⁵` | `0,9999999999999998` | `0,0748` |
| Naive rank-1 | `93,74%` | `0,00%` | `≈ 1e-15` | `0,99834` | `0,0343` |
| Naive multi-dir | `175,26%` | `9,38%` | `≈ 5e-15` (produto rompe) | `0,93740` | `0,1716` |

Os números exatos por execução ficam em `experimentos/EXP-029-mx4-bitexact-nullablate/resultados/run_01/resultado_exp029_run_01.json`.

---

## 3. `ShardStream-ExactForge`

### 3.1 Planejador de lifetimes e teto de disco

`plan_shard_lifetimes(index_json, budget_bytes=80 GiB)` (teto rígido de **80 GB** = 80 GiB) agrupa tensores do `model.safetensors.index.json` por camada (`layers.N`, `blk.N`, `h.N`), calcula o pico de disco temporário com prefetch de 1 camada e verifica:

$$
\text{peak\_temp\_bytes} \le 80\ \text{GiB}
$$

No índice sintético do `Kimi-K3.1-Pro` (`80` camadas × `4` shards × `3 GiB` = `320` shards, `1,561 TB` lógicos), o pico fica em **24 GiB** (`<= 80 GiB`); com teto de `4 GiB` o plano é corretamente rejeitado. Cada camada tem marcador atômico `layer_XX.blake3.done` e o worker roda em subprocesso isolado (`--worker`) para não vazar o cache Xet.

### 3.2 Codec `rANS` bit-exato adaptativo

- `Ordem-0`: tabela de frequências normalizada para `TOT = 4096` (`SCALE_BITS = 12`), estado em `[RANS_L, 256·RANS_L)`, `RANS_L = 2^{23}`;
- `Delta-rANS`: aplica `d[i] = (x[i] - x[i-1]) mod 256` antes do rANS;
- **Adaptativo**: codifica nos dois modos e grava o menor (cabeçalho `mode || len`), com canonicalização `-0.0 → +0.0` nos nibbles `E2M1` antes da codificação.

### 3.3 Páginas alinhadas de `256 KiB` seladas por BLAKE3

O container `AXK3` tem cabeçalho de 16 B (`magic || len || flags`) no início da primeira página; cada página tem exatamente `262.144 B`:

$$
\text{página} = \underbrace{\text{área de dados}}_{262.112\ B} \;\|\; \text{seal} = H_{\text{BLAKE3}}(\text{área}) \in \{0,1\}^{256}
$$

Qualquer alteração de 1 bit em qualquer página é detectada na verificação (`seals_ok = false`). O unpack é bit-exato e o resume após interrupção simulada retoma do marcador válido (`resumed=2`, `forged=1` para 3 camadas).

### 3.4 Perfis de forja

| Perfil | Nome | Conteúdo |
| --- | --- | --- |
| `A` | **Lossless Bit-Exact** | rANS bit-exato + páginas `256 KiB` seladas BLAKE3 |
| `B` | **REAP-Fisher + HermTT** | poda Fisher + cascata `HermTT-Orbit-⊢` 0-MUL |
| `C` | **Cartucho local 8 GiB + páginas frias 256 KiB** | cartucho quente de 8 GiB com páginas frias de 256 KiB sob demanda |

---

## 4. Portões locais `EXP-029` (`US$ 0,00`)

| Portão | Critério | Medido |
| --- | --- | ---: |
| `G1` | 4.064 pares E2M1×E4M3, erro inteiro/FP64 | `0` / `0` |
| `G1` | 65.536 pares BF16 Nibble-LUT | `0` erros |
| `G1` | 1.000 produtos escalares `K=3.584` (112 blocos) | `0` divergências |
| `G1` | sentinela `0xFF` / MUL no assembly | capturada / `0` |
| `G2/G3/G4` | recusa bilateral <= 0,5% / router flip 0,00% / cosseno >= 0,9999 | `≈ 0%` / `0,00%` / `≈ 1,0` |
| `G5` | rANS roundtrip bit-exato + 256 KiB selado + resume | OK |
