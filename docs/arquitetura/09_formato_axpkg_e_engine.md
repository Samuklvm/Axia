# Arquitetura 09 — Formato `.axpkg` v1, Axia-Forge (Abliteration) e Axia Engine Nativo C/AVX2 `0`-MUL

> **Status:** implementado e auditado em `EXP-016` (`run_01`). O `.axpkg` v1 é o contêiner binário paginado da Axia Geração 4 para pesos quantizados; o **Axia Engine** é o motor nativo C/AVX2 que executa inferência Transformer completa sem instruções de multiplicação nos laços quentes (`axia_matvec_*`), aposentando a dependência do `llama-server` para modelos convertidos.

---

## 1. Formato binário `.axpkg` v1

### 1.1 Layout físico

```text
+--------------------------------------------------------------+  offset 0
| Header 80 bytes (little-endian)                              |
|   0..7   magic  = "AXPK\x01\x00\x00\x00"  (AXPK\x01)         |
|   8..11  version = 1                                         |
|   12..15 header_size = 80                                    |
|   16..23 manifest_len                                        |
|   24..31 data_offset  (múltiplo de 256 KiB)                  |
|   32..39 total_size                                          |
|   40..71 sha256_global (32 B)                                |
|   72..75 page_size = 262144 (256 KiB)                        |
|   76..79 flags = 0                                           |
+--------------------------------------------------------------+
| Manifesto JSON (UTF-8) + padding de zeros até data_offset    |
+--------------------------------------------------------------+  data_offset
| Página 0 (256 KiB) — tensor 0 começa no offset 0 da página   |
| Página 1 (256 KiB) — próximo tensor alinhado a página        |
| ...                                                          |
+--------------------------------------------------------------+  total_size
```

- **Alinhamento:** `data_offset` é múltiplo de `page_size` e cada tensor começa em um múltiplo de `256 KiB` relativo à seção de dados — todas as páginas são contíguas e endereçáveis por `page_index = offset // 256 KiB`, prontas para o paginador `BT-Morse-VCM` (`EXP-015`) e para MMAP futuro.
- **Integridade:** `sha256_global = SHA-256(manifest_bytes || data_bytes)` (sem o header); cada tensor carrega `sha256` próprio do blob codificado; o `AxpkgReader` verifica o hash global na abertura e o hash do tensor em cada leitura (`verify=True`).
- **Streaming:** `AxpkgWriter` grava tensores em arquivo temporário com padding de página em blocos e só monta o arquivo final em `finalize()` (pico de memória = tensor corrente); `convert_safetensors_to_axpkg` consome shards um a um via `iter_safetensors` (parser próprio: 8 B header len + JSON + leitura posicional por tensor).

### 1.2 Manifesto JSON

```json
{
  "format": "axpkg",
  "version": 1,
  "page_size": 262144,
  "model": {"arch": "axia_engine_v1", "vocab_size": 64, "d_model": 64,
            "n_layers": 2, "n_heads": 4, "n_kv_heads": 2, "ffn_dim": 128,
            "max_seq": 128, "rope_theta": 10000},
  "tokenizer": {"type": "byte_lut", "vocab": ["...", "..."]},
  "tensors": [
    {"name": "ax.token_emb", "codec": "Q8_EMBED", "shape": [64, 64], "dtype": "int8",
     "offset": 0, "page_index": 0, "nbytes": 4096, "pages": 1,
     "shift": 0, "sha256": "..."}
  ],
  "meta": {"source_format": "safetensors", "shards": ["..."]}
}
```

O **tokenizer embutido** viaja no manifesto (`tokenizer.vocab` / `tokenizer.json`), eliminando dependência externa no runtime; `meta` registra origem, shards e modo de conversão.

### 1.3 Codecs `MUL=0`

| Codec | Armazenamento | Uso | Reconstrução (sem `mul`) |
| --- | --- | --- | --- |
| `Q8_EMBED` | `int8` cru (`1 B`/peso) + `shift` diádico | embeddings, projeções lineares, `lm_head` | `int8` carregado direto; no matvec o produto `w*x` é feito por soma de deslocamentos (`<<`, `+=`) e o acumulador deslocado por `>> shift` |
| `T3_DYADIC_LUT` | códigos 2-bit (4 pesos/byte) + LUT `[0,+1,-1,0]` | pesos ternários/diádicos | indexação em LUT de 4 entradas (`indexação = shifts + máscaras`, zero multiplicação) |
| `GHP_BANACH_V1` | duas metades nibble-plane (baixo/alto) empacotadas 2 nibbles/byte | camada lossless de container compatível com o pipeline GHP-Banach (`EXP-007`) | remontagem `lo | (hi << 4)` bitwise; lossless para qualquer `int8` |
| `Q16_FIXED` | `int16` cru | normas, biases, escalas inteiras | leitura direta `int16` |

> **Honestidade:** `GHP_BANACH_V1` aqui é a camada de container lossless nibble-plane `v1` (0 MUL); os transforms Wavelet 5/3 + FWHT + Golay do `EXP-007` permanecem no codec de pesquisa `ghp_banach_v1` do registro. O codec de container foi mantido simples e verificável para permitir streaming e auditoria de assembly.

### 1.4 Cache LRU e `max_hot_mib`

`AxpkgReader(path, max_hot_mib=M)` mantém um `OrderedDict` de páginas de `256 KiB`:

- `max_pages = max(1, floor(M * 1 MiB / 256 KiB))`;
- acerto promove a página para o fim (MRU); falta lê a página com `seek + read` e despeja a mais antiga (LRU) quando `len(cache) > max_pages`;
- estatísticas: `pages_loaded`, `hits`, `misses`, `evictions`, `hot_pages`, `hot_bytes`;
- tensores que cruzam páginas são remontados por fatia (`get_tensor_raw`) e verificados por SHA-256 antes do decode.

---

## 2. Abliteration cirúrgica

Dada uma matriz de pesos $W\in\mathbb{R}^{m\times n}$ (linhas = dimensão de saída/oculta) e a direção de recusa $r\in\mathbb{R}^{m}$ normalizada ($\hat r = r/\|r\|$):

$$W' = W - \lambda\, \hat r\,(\hat r^\top W) = W - \lambda\,\hat r\hat r^\top W, \qquad \lambda = 1 \text{ por padrão}.$$

- **Residual de projeção:** $\|\hat r^\top W'\| / (\|\hat r^\top W\| + \varepsilon) < 10^{-5}$ (com $\lambda=1$, uma segunda passada de projeção compensa arredondamento e leva o residual a $\sim 10^{-16}$ em `float64`);
- **Energia ortogonal:** a componente $W_\perp = W - \hat r(\hat r^\top W)$ é preservada; exige-se $\ge 99\%$ da energia ortogonal original após o cast para o dtype de saída;
- **Streaming:** `abliterate_safetensors_file` percorre o `.safetensors` tensor a tensor (pico = tensor corrente), aplica a projeção aos tensores 2D alvo (por nome ou heurística `weight` com dimensão de entrada compatível) e grava um novo `.safetensors` quando `out_path` é dado.

---

## 3. Axia Engine nativo C/AVX2 `0`-MUL

### 3.1 Kernel (`axia_engine/csrc/axia_engine_avx2.c`)

Compilado com `python -m ziglang cc -O3 -march=native -shared -o build/axia_engine_avx2.dll` e `-S` para auditoria. Os laços quentes **`axia_matvec_*`** são auditados com `0` instruções `mul/imul/vmul*/vfmadd*` (`mul_instructions_total == 0` no `.s`):

- **`axia_matvec_q8` (`axia_matvec_q8_add`)**: produto matriz `int8 [rows, cols]` × vetor `int32 [cols]` acumulado em `int32`; cada `w*x` é decomposto por soma de deslocamentos do vetor (`x << bit` para cada bit do valor absoluto de `w`, com sinal) e o acumulador é deslocado por `>> shift` — **zero multiplicações**, com vetorização automática AVX2 (`vpaddd`/`vpslld`/`vpmovsxbd`) quando benéfica.
- **`axia_embedding_q8`**: cópia de linha `int8` para `int32` com deslocamento (`<< shift`), sem MUL.
- **`axia_rmsnorm_dyadic`**: normalização diádica sem multiplicação — estima a escala por `max(|x|)` e `clz` (leading zeros), normaliza `x << shift` e aplica o peso `int8` por soma de deslocamentos.
- **`axia_rope_dyadic` / `axia_rope_dyadic_inv`**: rotação posicional por lifting diádico (3 cisalhamentos com deslocamentos variáveis por `pos`/cabeça par), invertível, sem MUL.
- **`axia_attention_gqa`**: atenção com GQA (`n_heads` consultas compartilham `n_kv_heads` chaves/valores), KV-cache fixo `[max_seq, kv_dim]` em `int32`, scores por produto shift-add (`0` MUL), softmax linearizado inteiro (`max(0, s - max + bias)`) e média ponderada por shift-add.
- **`axia_swiglu_dyadic`**: ativação SwiGLU aproximada por `silu(x) ≈ x>0 ? x : x>>2` e produto shift-add — sem MUL.
- **`axia_dot_i32` / `axia_dot_i32_shift`**: utilitários de produto interno shift-add (usados por atenção e auditoria).

### 3.2 Runtime (`axia_engine/runtime.py`)

- **`build_native_kernel()`** compila DLL + `.s` via `ziglang cc` e audita instruções de multiplicação (`mul_instructions_total`, `zero_mul_assembly`, `mul_in_matvec_functions`).
- **`AxiaEngine(axpkg_path, max_hot_mib=4.0)`** abre o `AxpkgReader` (LRU 256 KiB), carrega os tensores do modelo canônico `axia_engine_v1`, valida `model`/`tokenizer` e aloca KV-cache fixo `[L, max_seq, kv_dim]`.
- **Forward completo:** embedding → para cada camada: `RMSNorm diádica` → `W_q/W_k/W_v` (`axia_matvec_q8`) → `RoPE diádica` → append no KV-cache → `atenção GQA` → `W_o` + residual → `RMSNorm` → `W_gate/W_up` → `SwiGLU` → `W_down` + residual → `norm final` → `lm_head` logits.
- **Amostragem anti-loop:** top-k inteiro, penalidade de repetição por subtração inteira e bloqueio de n-gramas repetidos (se o último tri/tetragrama já ocorreu 2×, suprime o próximo token previsto e escolhe o segundo colocado); `seed` determinístico.
- **Streaming com cancelamento:** `generate(..., stream=True, cancel_event=threading.Event())` produz tokens incrementalmente e verifica `cancel_event` a cada token.
- **Referência Python:** `reference_forward` replica a mesma aritmética inteira com `numpy int64` para teste de equivalência bit-a-bit dos logits do motor nativo.

### 3.3 Integração

- `mako/core/registro.ax`: contrato do `reasoner` ampliado com `engine=axia_engine_native;axpkg=v1;EXP-016` (provider `llama_server_lazy` preservado para compatibilidade).
- CLI: `axia forge inspect <arquivo.axpkg>`, `axia forge convert <shards...> --out <saida.axpkg> [--abliterate-direction dir.npy] [--lam 1.0]`, `axia engine bench <modelo.axpkg>` e `axia engine chat <modelo.axpkg> --prompt ...`.

### 3.4 Limites de validade

1. O motor nativo implementa Transformer completo em aritmética inteira `0-MUL` com aproximações diádicas explícitas de RMSNorm, RoPE, softmax e SwiGLU; não é bit-equivalente a um Transformer FP16 de referência.
2. `EXP-016` prova o pipeline completo com um Transformer sintético pequeno (arquitetura `axia_engine_v1`, pesos determinísticos) e testa o conversor/abliteration em `.safetensors` sintéticos; modelos abertos reais em `.cache_models/` podem ser convertidos pelas receitas de nuvem, mas nenhum peso é commitado.
3. `Q8_EMBED` é quantização inteira de 8 bits com deslocamento diádico; a perda de qualidade em modelos grandes depende de calibração/abliteration e deve ser medida por avaliação a jusante.


---

## 4. Conversão canônica HuggingFace → Axia Engine (v0.4.1-alpha)

O conversor `convert_hf_to_axia_engine_axpkg` (`axia_forge/converter.py`) lê shards `.safetensors` de modelos Llama/Qwen2/Qwen3 em streaming e escreve um `.axpkg` v1 já no contrato canônico `axia_engine_v1`:

| Tensor HF | Tensor canônico | Codec / escala |
| --- | --- | --- |
| `model.embed_tokens.weight` | `ax.token_emb` | `Q8_EMBED` diádico (`shift = 12 - shift_q`) |
| `model.layers.{i}.self_attn.{q,k,v,o}_proj.weight` | `ax.layers.{i}.{wq,wk,wv,wo}` | `T3_DYADIC_LUT` (ternário 2-bit, `shift = -e`, `W ≈ 2^e·T`) |
| `model.layers.{i}.mlp.{gate,up,down}_proj.weight` | `ax.layers.{i}.{w_gate,w_up,w_down}` | `T3_DYADIC_LUT` |
| `model.layers.{i}.{input_layernorm,post_attention_layernorm}.weight` | `attn_norm` / `ffn_norm` | `Q8_EMBED` Q6 (`64 = 1.0`) |
| `model.norm.weight` | `ax.final_norm` | Q6 int8 |
| `lm_head.weight` (ou empatado com embedding) | `ax.lm_head` | `T3_DYADIC_LUT` ou `Q8_EMBED` (tied) |

- `--codec t3` (alias `t3` → `T3_DYADIC_LUT`), `--arch auto|axia-engine|raw`, `--hf-config config.json` e `--page-size` (default HF `16384` B para reduzir padding de alinhamento; o default histórico do `AxpkgWriter` continua `262144` B).
- Uso: `axia forge convert .cache_models/<modelo> --out .cache_models/mako_native_v1.axpkg --codec t3` e `axia engine bench .cache_models/mako_native_v1.axpkg --tokens 8 --repeats 2`.
- Prova real `EXP-016 run_02_real_model` (`hf-internal-testing/tiny-random-LlamaForCausalLM`): compressão **4.27×** (`4,131,280` B → `966,672` B), **137.48 tok/s**, RSS **37.9 MB** (pico **37.9 MB**), `zero_mul_matvec=true`, `mul_in_matvec_functions=0`. O benchmark nativo agora reporta `rss_mb`, `peak_rss_mb`, `axpkg_bytes` e `zero_mul_matvec`; o KV de referência numpy só é alocado em `reference_forward()`.
- A decodificação em produção usa o `AxiaEngine` nativo; o `run_01` continua sendo a prova de equivalência bit-a-bit com a referência `int64` no Transformer sintético.
