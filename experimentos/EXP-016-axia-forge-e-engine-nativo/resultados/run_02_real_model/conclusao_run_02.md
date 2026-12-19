# Conclusão — EXP-016 `run_02_real_model` (modelo aberto HF → Axia-Forge T3 → Axia Engine 0-MUL)

## Modelo real
- Repositório HF: `hf-internal-testing/tiny-random-LlamaForCausalLM` (`['LlamaForCausalLM']` / `llama`).
- Fonte local (não versionada, apenas `.cache_models/`): `.cache_models/tiny-random-LlamaForCausalLM/model.safetensors` com `4,131,280` bytes.
- Config canônica `axia_engine_v1`: `d_model=16`, `n_layers=2`, `n_heads=4`, `n_kv_heads=4`, `ffn_dim=64`, `vocab_size=32000`, `max_seq=1024`.

## Comandos executados de verdade
```bash
python -m axia_lang forge convert .cache_models/tiny-random-LlamaForCausalLM --out .cache_models/aria_native_v1.axpkg --codec t3
python -m axia_lang engine bench .cache_models/aria_native_v1.axpkg --tokens 16 --repeats 3 --hot-mib 4
```

## Números medidos (`resultado_exp016_run_02_real_model.json` / `.csv` / `.png`)
| Métrica | Valor |
| --- | --- |
| Compressão (fonte → `.axpkg` t3) | **4.27×** (`4,131,280` B → `966,672` B) |
| Throughput nativo (mediana) | **137.48 tok/s** (`7.27` ms/token) |
| RAM RSS final / pico | **37.9 MB** / **37.9 MB** |
| 0 MUL no MatVec | `zero_mul_matvec=True`, `mul_in_matvec_functions=0`, `mul_instructions_total=0` |
| Assembly auditado | `8959` linhas, `zero_mul_assembly=True` |
| Tensores / codecs no `.axpkg` | `21` tensores · `{"T3_DYADIC_LUT": 15, "Q8_EMBED": 6}` |
| Páginas | `16384` B (alinhamento a páginas; potência de dois) |
| Tempo de forge / bench | `0.23 s` / `0.59 s` |

## O que foi provado
1. O pipeline real `HuggingFace safetensors → Axia-Forge (--codec t3) → .axpkg canônico → Axia Engine C/AVX2` funciona ponta a ponta com pesos abertos reais, sem carregar o modelo inteiro em RAM (streaming tensor a tensor).
2. As lineares viram `T3_DYADIC_LUT` (ternário `{-1,0,+1}` empacotado 2 bits, LUT 0-MUL) com escala diádica `W ≈ 2^e·T`; embeddings usam `Q8_EMBED` diádico; RMSNorm usa Q6 `int8` (`64 = 1.0`); `lm_head` empatado reaproveita o embedding quando `tie_word_embeddings=true`.
3. O benchmark nativo (`axia engine bench`) reporta tokens/s, ms/token, RAM RSS (baseline/pico/final), bytes do `.axpkg` e auditoria de assembly com **0 instruções de multiplicação** e **0 MUL nos laços de MatVec**.
4. Nenhum peso foi commitado: `.cache_models/` e `*.axpkg`/`*.safetensors`/`*.gguf` ficam fora do git.

## Limites honestos
- A quantização ternária diádica e as aproximações inteiras (RMSNorm/RoPE/softmax/SwiGLU) priorizam `0-MUL` e compressão; esta prova mede pipeline, compressão, memória e desempenho, não perplexidade/qualidade linguística.
- O tokenizer embutido no `.axpkg` é o `byte_fallback` do Axia Engine (não o BPE original do HF).
- `run_01` (Transformer sintético, equivalência bit-a-bit com referência `int64`) permanece intacto e é a prova de correção numérica do kernel; `run_02_real_model` é a prova de conversão de um modelo aberto real.
