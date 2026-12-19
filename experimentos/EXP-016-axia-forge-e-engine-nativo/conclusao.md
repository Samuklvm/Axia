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
- Modelo aberto real: `.cache_models/` contém apenas `.gguf` (Dolphin 1.5B), que não é convertido pelo conversor Safetensors; as receitas `cloud_recipes/forge_colab_model.py` e `distill_teacher_to_axpkg.py` permitem converter modelos abertos reais na nuvem. **Nenhum peso foi commitado** (`*.axpkg`, `*.safetensors`, `*.gguf` no `.gitignore`).

## Limites honestos

- O Transformer de prova é sintético pequeno (`V=64, D=64, L=2, H=4, KVH=2, F=128`); o resultado prova o pipeline completo e a aritmética 0-MUL, não a qualidade linguística de um modelo grande.
- As aproximações diádicas de RMSNorm/RoPE/softmax/SwiGLU são deliberadas para manter `MUL=0`; um modelo convertido de escala real exige avaliação a jusante (perplexidade/qualidade) e possível calibração de shifts.
- O `GHP_BANACH_V1` do contêiner é a camada lossless nibble-plane v1; os transforms Wavelet/FWHT/Golay do `EXP-007` seguem no codec de pesquisa do registro.
