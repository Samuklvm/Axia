# Conclusão — EXP-016 (`Axia-Forge` + `Axia Engine` nativo C/AVX2 `0`-MUL)

## O que foi provado

1. **Formato `.axpkg` v1:** contêiner binário com header `AXPK\x01`, manifesto JSON + tokenizer embutido, SHA-256 global (`manifesto || dados`) e SHA-256 por tensor, páginas contíguas de `256 KiB` com todo tensor alinhado a página (`data_offset % 262144 == 0`). Escrita e leitura são streaming/LRU (`AxpkgReader` com `max_hot_mib`), com detecção de 1 byte alterado e roundtrip lossless de `Q8_EMBED`, `T3_DYADIC_LUT`, `GHP_BANACH_V1` (nibble-plane) e `Q16_FIXED`.
2. **Abliteration cirúrgica:** $W' = W - \lambda \hat r\hat r^\top W$ atinge resíduo de projeção `~1e-16` (`< 1e-5`) e preserva `100%` da energia ortogonal (`>= 99%`) em `float32/float64`, inclusive em modo streaming tensor-a-tensor sobre `.safetensors`.
3. **Conversor streaming denso + MoE:** shards `.safetensors` são lidos tensor a tensor (parser próprio, sem carregar o arquivo inteiro); experts MoE são detectados e contabilizados (`layers_moe`) e o `.axpkg` resultante é inspecionável e paginado.
4. **Axia Engine nativo C/AVX2 `0`-MUL:** o assembly `.s` compilado com `ziglang cc -O3 -march=native` tem **`mul_instructions_total == 0`** (zero `mul/imul/pmul*/vpmul*/vfmadd*` em todo o arquivo, incluindo os laços quentes `axia_matvec_q8`/`axia_matvec_q8_add`) e usa AVX2 (`ymm`, `vpaddd`, `vpmovsxbd`). O forward nativo completo (`Q8_EMBED`, RMSNorm diádica, RoPE diádica, GQA + KV-cache fixo, SwiGLU diádico) produz logits **bit-a-bit idênticos** à referência numpy `int64` (`max_abs_diff == 0`), gera tokens determinísticos por seed, suporta streaming com cancelamento (`threading.Event`) e amostragem anti-loop.

## Números reais (`resultados/run_01/resultado_exp016_run_01.json`)

- Codecs roundtrip: `4/4` OK; alinhamento de páginas: OK (`262144 B`); `tamper_detected = true`.
- Conversão streaming (2 shards, 7 tensores, `3` experts/roteador MoE detectados): `.axpkg` com páginas de `256 KiB`, SHA-256 global registrado.
- Abliteration: resíduo `< 1e-5`, preservação ortogonal `>= 99%`; streaming modificou os tensores 2D alvo.
- Engine: `asm_lines` ~8.9k, `mul_instructions_total = 0`, `mul_in_matvec_functions = 0`, `0` divergências de logits em todas as posições do prompt `"axia"`; throughput medido da ordem de centenas de tokens/s no Transformer sintético (Ryzen 5 5600GT, 1 processo; limite de 6 threads respeitado — o kernel é single-thread).
- Modelo aberto real (`run_02_real_model`, v0.4.1-alpha): o `.cache_models/` local tinha apenas `.gguf` (Dolphin 1.5B) na v0.4.0; na v0.4.1 foi baixado um modelo aberto HF compacto (`hf-internal-testing/tiny-random-LlamaForCausalLM`) e convertido pelo novo conversor canônico HF → `.axpkg` `axia_engine_v1` com `--codec t3` (ver seção `run_02_real_model` abaixo). As receitas `cloud_recipes/forge_colab_model.py` e `distill_teacher_to_axpkg.py` seguem disponíveis para modelos maiores. **Nenhum peso foi commitado** (`*.axpkg`, `*.safetensors`, `*.gguf` e `.cache_models/` no `.gitignore`).

## Limites honestos

- O Transformer de prova é sintético pequeno (`V=64, D=64, L=2, H=4, KVH=2, F=128`); o resultado prova o pipeline completo e a aritmética 0-MUL, não a qualidade linguística de um modelo grande.
- As aproximações diádicas de RMSNorm/RoPE/softmax/SwiGLU são deliberadas para manter `MUL=0`; um modelo convertido de escala real exige avaliação a jusante (perplexidade/qualidade) e possível calibração de shifts.
- O `GHP_BANACH_V1` do contêiner é a camada lossless nibble-plane v1; os transforms Wavelet/FWHT/Golay do `EXP-007` seguem no codec de pesquisa do registro.


---

## Prova real `run_02_real_model` (v0.4.1-alpha) — modelo aberto HF → Forge T3 → Engine 0-MUL

- **Modelo:** `hf-internal-testing/tiny-random-LlamaForCausalLM` (`['LlamaForCausalLM']`), `model.safetensors` com `4,131,280` bytes em `.cache_models/tiny-random-LlamaForCausalLM/` (não versionado).
- **Comandos reais:** `python -m axia_lang forge convert .cache_models/tiny-random-LlamaForCausalLM --out .cache_models/mako_native_v1.axpkg --codec t3` e `python -m axia_lang engine bench .cache_models/mako_native_v1.axpkg --tokens 16 --repeats 3 --hot-mib 4`.
- **`.axpkg`:** `.cache_models/mako_native_v1.axpkg` com `966,672` bytes (`21` tensores; codecs `{"T3_DYADIC_LUT": 15, "Q8_EMBED": 6}`; páginas de `16384` B; `sha256=3dd12a98d1a8863a…`).
- **Métricas medidas:** compressão **4.27×**; throughput nativo **137.48 tok/s** (`7.27` ms/token); RAM RSS **37.9 MB** (baseline `34.4` MB, pico **37.9 MB**); `zero_mul_matvec=true`, `mul_in_matvec_functions=0`, `mul_instructions_total=0`, `asm_lines=8959`.
- **Artefatos:** `resultados/run_02_real_model/resultado_exp016_run_02_real_model.json`, `resumo_exp016_run_02_real_model.csv`, `exp016_run_02_real_model_metricas.png` e `conclusao_run_02.md`. O histórico `run_01` permanece intacto.
- **Limites honestos:** o modelo compacto disponível no mirror HF a ~0,15 MB/s foi o `tiny-random-LlamaForCausalLM` (pesos aleatórios determinísticos, arquitetura Llama real); a prova cobre conversão real de safetensors, compressão, memória e desempenho 0-MUL, não qualidade linguística. O tokenizer embutido é o `byte_fallback` do Axia Engine.
