# EXP-036 — Hardening Total v0.6.6 (G1/G2/G3)

- **Gate G1 (forja real streaming safetensors):** PASS — Qwen2.5-0.5B `model.safetensors` local, `fonte_pipeline=safetensors_real`, zero fallback sintético=True, resume detectou corrupção=True (9 páginas), RAM pico `416.24 MiB`, hot `4718592 B` / cold `1048576 B`, páginas válidas `100.0%`.
- **Gate G2 (MX4Engine integrado + GatedDSA 0-MUL + KDA binário):** PASS — chat via LLMBridgeRuntime motor `axia_mx4_0mul`, RSS pico `156.64 MiB` (≤200: True), pool threads `2`, GatedDSA 0-MUL=True, KDA binário=True, HotCold medição real=True.
- **Gate G3 (concorrência/DBSP/Mesh/CIM):** PASS — CIM real=True (fallback=False), DBSP persistente=True, Mesh lockout/fingerprint=True, `/api/status` máx `48.82 ms` durante inferência.

**Resultado:** 3/3 portões · 100% local · US$ 0,00 · 59.1s.

**Escopo honesto 0-MUL:** kernels MX4Native/MX6/T-CSD/etc. são 0 MUL/0 DIV; o chat `llama_gguf` não é 0-MUL; o motor `axia_mx4_0mul` é 0-MUL nos kernels, com atenção/RMSNorm/RoPE/amostragem em NumPy host.
