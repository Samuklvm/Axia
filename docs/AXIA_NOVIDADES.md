<div align="center">

<p align="center">
  <a href="../README.md"><img src="https://img.shields.io/badge/%E2%86%90%20Voltar%20ao%20README-141413?style=for-the-badge" alt="Voltar ao README"></a>
  <a href="MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/Ver%20Novidades%20do%20Mako%20Studio%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Novidades do Mako"></a>
</p>

# ⚡ Axia (`.ax`) — Linguagem, Motor 0-MUL & LocalForge

**Tudo o que há de novo no núcleo científico e de compilação da Axia.**

</div>

---

## 🎯 Linha do Tempo da Axia (Núcleo & Motor)

| Release | Marco | Evidência Científica | Notas |
| :---: | :--- | :--- | :--- |
| **`v0.7.3`** | **Motor C99 AVX2+FMA+F16C Multi-Thread (`<= 4T`) Zero-Perda (`axia_forge/csrc/forge_fast.c`):** aceleração real de **`~18–20×`** na compressão `SC-SLBF-Delta` / `MXFP4` / `T-CSD` (`80 min → ~4,5–5 min/camada` em Ryzen 5 5600GT) mantendo **0% de perda (`0,000000000%`)** frente ao Python puro, além do canário real `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` `L0..L1` selado (`20,3×` de compressão real). | [`test_forge_fast_zero_loss.py`](../aria/tests/test_forge_fast_zero_loss.py): MXFP4 & T-CSD **bit-exact** · `min_logit_cos = 1.00000000` · `L0..L1` `tier0_min_cos = 0.99240` (`0` pausas RAM) | [`RELEASE_NOTES_v0.7.3.md`](RELEASE_NOTES_v0.7.3.md) |
| **`v0.6.7`** | **Forja Anti-Crash + Ponte Híbrida Kimi (`.axpkg-v6.5`):** `StreamingSafetensorsReader` em `seek()` + `readinto()` (`0 mmap`), `SystemRAMWatchdog` global (`<= 75%` RAM), bases `SC-SLBF-Delta` em FP16 (`<= 4` threads), `896/896` experts MXFP4 U8 e motor `kimi_k31_axpkg65` (`KDA 6 MiB` + `GatedDSATop2048` 0-MUL + Top-K MoE sob demanda). | [`EXP-037`](../experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md): **3/3 PASS** · RSS **`50,86 MiB`** (`≤ 200 MiB`) · Tier-0 `cos ≥ 0,9931` | [`RELEASE_NOTES_v0.6.7.md`](RELEASE_NOTES_v0.6.7.md) |
| **`v0.6.6`** | **Operação Endurecimento Total:** forja streaming real `Safetensors` (`weight_map`), `--resume` com verificação BLAKE3, `MX4Engine` integrado (`<= 200 MiB`), `/api/status < 50 ms`, DBSP persistente e CIM real NVMe/SATA. | [`EXP-036`](../experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md): **3/3 PASS** · `0` fallback sintético | [`RELEASE_NOTES_v0.6.6.md`](RELEASE_NOTES_v0.6.6.md) |
| **`v0.6.5`** | **LocalForge Split 72 GiB & Storage Livre:** kernels `MXFP6/T-CSD` 0-MUL (AVX2 + Vega 7 WGSL), `SC-SLBF-Delta` 3-Tier, `Full-NullAblate-CoT` reversível (`--ablate off`) e layout multi-SSD NVMe+SATA com migração BLAKE3. | [`EXP-035`](../experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md): **8/8 PASS** · `0` bits divergentes no resume | [`RELEASE_NOTES_v0.6.5.md`](RELEASE_NOTES_v0.6.5.md) |
| **`v0.6.3`** | **`G_rms` RMSNorm-aware + `DFlash2` + `Axia-Mesh` MLS-Diode:** `0,00%` router flip, prefill `20,91×`, especulação lossless `5,38×`, transporte X25519+BLAKE3 com `0,0000 bits` de vazamento. | [`EXP-032`](../experimentos/EXP-032-dflash2-speculative-nvme/resultados/run_01/conclusao.md) · [`EXP-033`](../experimentos/EXP-033-axia-mesh-mls-diode/resultados/run_01/conclusao.md) | [`RELEASE_NOTES_v0.6.3.md`](RELEASE_NOTES_v0.6.3.md) |
| **`v0.6.1`** | **Axia Nativa Self-Hosting DDC & `PolyΔ-WIT-Immune`:** compilador C99 + `.ax` atingindo ponto fixo (`Stage1 == Stage2`) e layout Q24.8 `0-MUL / 0-DIV`. | [`EXP-030`](../experimentos/EXP-030-self-hosting-ddc/conclusao.md) · [`EXP-031`](../experimentos/EXP-031-polydelta-wit-immune/conclusao.md) | [`RELEASE_NOTES_v0.6.1.md`](RELEASE_NOTES_v0.6.1.md) |

---

## ⚙️ Pilares Técnicos da Linguagem `.ax`

1. **Aritmética `0-MUL / 0-DIV`:** kernels nativos em [`axia_engine/csrc/`](../axia_engine/csrc/) e [`axia_engine/shaders/`](../axia_engine/shaders/) auditados no assembly.
2. **Proveniência Estática & Capacidades Lineares:** todo dado externo nasce `[untrusted] @ io.web` e não pode contaminar estado `[trusted]` nem DOM sem passar pelo `TaintGuard`; mutações exigem `ProvaPortao` de uso único.
3. **Forja Local Segura em 13,89 GiB UMA:** `seek()` + `readinto()` sem `mmap` gigante, `SystemRAMWatchdog` em `75%` da RAM física e cap `<= 4` threads na compressão.
4. **Compilador `Portal DBSP`:** gera HTML+CSS+JS limpos com atualização incremental (`Δ == 0` não re-renderiza).

```powershell
# Planejar ou executar a Forja Anti-Crash (72 GiB Split, --ablate off)
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
axia check aria/app/aria_desktop.ax
python scripts/run_all_tests.py
```
