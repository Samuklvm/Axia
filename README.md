<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-ATIVO-D97757?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Aria Studio

**Linguagem de computação cognitiva 0-MUL com proveniência formal e UI declarativa — e seu ecossistema desktop local-first escrito 100% em Axia.**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.6.7.md"><img src="https://img.shields.io/badge/Release-v0.6.7-D97757?style=flat-square&labelColor=141413" alt="Release v0.6.7"></a>
  <a href="experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--037-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-037 3/3 PASS"></a>
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
  <img src="https://img.shields.io/badge/Engine%20RSS-%E2%89%A4%20200%20MiB-6CB8C6?style=flat-square&labelColor=141413" alt="RSS <= 200 MiB">
  <img src="https://img.shields.io/badge/Hardware-13.89%20GiB%20UMA%20Ready-8b5cf6?style=flat-square&labelColor=141413" alt="UMA Ready">
</p>

[Visão Geral](#-o-ecossistema) · [Novidades v0.6.7](#-destaque--v067-forja-anti-crash--ponte-híbrida-kimi) · [Arquitetura](#-arquitetura) · [Quickstart](#-quickstart) · [Evidência Científica](#-placar-científico-auditado) · [Mapa do Repo](#-mapa-do-repositório)

</div>

---

## ✦ O Ecossistema

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>⚡ Linguagem Axia (<code>.ax</code> · Cálculo ΔΦ)</h3>
      <p>Construída de primeiros princípios para segurança verificável e eficiência extrema em silício doméstico:</p>
      <ul>
        <li><b>Aritmética 0-MUL / 0-DIV:</b> kernels C/AVX2 e WGSL (Vega 7) auditados no assembly sem instruções de multiplicação na inferência.</li>
        <li><b>Proveniência na tipagem:</b> fluxo <code>[untrusted] @ io.web</code> bloqueado em tempo de compilação antes de tocar estado <code>[trusted]</code> ou DOM (anti-XSS).</li>
        <li><b>Capacidades lineares:</b> mutações exigem <code>ProvaPortao</code> de uso único e <code>Segredo&lt;T&gt;</code> protegido via Windows DPAPI.</li>
        <li><b>Portal DBSP:</b> UI declarativa compilada em HTML+CSS+JS limpos com atualização incremental (<code>Δ == 0</code> não re-renderiza).</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🖥️ Aria Studio (100% em <code>.ax</code>)</h3>
      <p>O primeiro aplicativo desktop real escrito em Axia, rodando sobre WebView2 sem Electron nem Node:</p>
      <ul>
        <li><b>Motor Híbrido Local:</b> alterna nativamente entre <code>kimi_k31_axpkg65</code> (Split NVMe+SATA 72 GiB), <code>axia_mx4_0mul</code> e <code>llama_gguf</code>.</li>
        <li><b>Memória Literal + DBSP:</b> <code>Verbatim-Δ</code> bitemporal em blocos de 256 KiB com <code>ChronoBoot</code> (<code>voltar_tempo</code>) verificado por BLAKE3.</li>
        <li><b>Multi-Agente &amp; Engenharia:</b> Orquestrador de Threads (Sub-Arias), Aria Duet, <code>RepoEngineer</code> com mandato explícito e <code>Axia-Mesh</code> MLS-Diode.</li>
        <li><b>Padrão <code>@excelencia</code>:</b> contraste WCAG 2.1 AA, zero <code>transition: all</code>, zero slop visual.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 🚀 Destaque — v0.6.7: Forja Anti-Crash + Ponte Híbrida Kimi (`EXP-037`)

> **Notas completas em 4 idiomas:** [`docs/RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md) · **Auditoria científica:** [`EXP-037 run_01`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md)

A **v0.6.7** torna a forja streaming e a inferência do **Kimi-K3.1-Pro-OBLITERATED** (`.axpkg-v6.5` Split `72 GiB`) seguras em máquinas reais Windows 11 com `13,89 GiB` de RAM unificada (UMA), eliminando congelamentos de memória e conectando o motor híbrido diretamente à Aria Studio.

| Pilar | Implementação v0.6.7 | Evidência Auditada (`EXP-037`) |
| :--- | :--- | :--- |
| **Leitura Zero-mmap** | [`StreamingSafetensorsReader`](axia_forge/hf_stream.py) reescrito com `seek()` + `readinto()` em buffer reutilizável fixo (`32 MiB`) | `mmap_used = False` · zero pressão no Working Set do Windows |
| **Guardião de RAM Global** | [`SystemRAMWatchdog`](axia_forge/ram_watchdog.py) monitora a RAM física inteira (`psutil`), pausa a `> 75%` e retoma em `<= 68%` | Pausa cooperativa com checkpoint intacto e retomada validada |
| **MoE FP16 &amp; Cap ≤ 4T** | [`sc_slbf_delta.py`](axia_forge/sc_slbf_delta.py) + [`local_forge_k31.py`](axia_forge/local_forge_k31.py): bases em `float16`, decode 1-por-1, `MAX_THREADS = 4` | Tier-0 `cos ≥ 0,9931` (`>= 0,990`) · `896/896` experts U8 MXFP4 roteados |
| **Ponte Híbrida Kimi** | [`KimiV65HybridEngine`](axia_engine/kimi_v65_engine.py) (`kimi_k31_axpkg65`) com paginação 256 KiB, `KDAPagedState` (`6 MiB`), `GatedDSATop2048` 0-MUL e Top-K MoE sob demanda | Subprocesso E2E **`50,86 MiB`** RSS (`≤ 200 MiB`) · `0` NaN/Inf · SSE no chat |
| **Blindagem Científica** | Integridade imutável sobre todo o acervo histórico `EXP-001..036` | `3/3` portões `EXP-037` · **392/392** testes verdes (`run_all_tests.py`) |

---

## 🧭 Arquitetura

```mermaid
flowchart LR
    subgraph STUDIO["Aria Studio · 100% Axia (.ax)"]
        UI["aria_studio.ax<br/>Portal DBSP · 2 Temas · SSE"]
        CORE["agente_aria.ax + registro.ax<br/>Threads · Duet · Mesh · Connectors"]
        UI <--> CORE
    end

    subgraph SAFETY["Segurança & Memória Formal"]
        TG["TaintGuard<br/>[untrusted] @ io.web"]
        DB["Verbatim-Δ + DBSP<br/>ChronoBoot BLAKE3"]
        VAULT["Segredo&lt;T&gt;<br/>Windows DPAPI"]
    end

    subgraph FORGE["LocalForge Anti-Crash (v0.6.7)"]
        STREAM["seek() + readinto()<br/>0 mmap · ≤ 4 Threads"]
        WD["RAMWatchdog ≤ 75%<br/>SC-SLBF-Delta FP16"]
        SPLIT[".axpkg-v6.5 Split<br/>Hot NVMe + Cold SATA"]
        STREAM --> WD --> SPLIT
    end

    subgraph ENGINE["Motores Híbridos (RSS ≤ 200 MiB)"]
        KIMI["kimi_k31_axpkg65<br/>KDA 6 MiB · GatedDSA 0-MUL<br/>Top-K MoE sob demanda"]
        MX4["axia_mx4_0mul<br/>AVX2 + Vega 7 WGSL"]
        GGUF["llama_gguf<br/>Lazy System 2"]
    end

    CORE --> TG --> DB
    CORE --> VAULT
    SPLIT --> KIMI
    CORE <--> KIMI
    CORE <--> MX4
    CORE <--> GGUF
```

---

## ⚡ Quickstart

```powershell
# 1. Instalar em modo editável (Python 3.10+; Windows x64 para AVX2 + WebView2)
pip install -e ".[desktop]"

# 2. Abrir o App Desktop Aria Studio (100% .ax)
aria app

# 3. Planejar ou executar a Forja Anti-Crash Split NVMe+SATA (72 GiB, --ablate off)
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>

# 4. Verificar contratos estáticos .ax e rodar toda a suíte isolada
axia check aria/app/aria_desktop.ax
python scripts/run_all_tests.py
```

<details>
<summary><b>Exemplo: como o compilador <code>.ax</code> bloqueia <code>untrusted</code> e XSS antes de executar</b></summary>

```ax
// 1) Dado de rede nasce [untrusted] @ io.web; atribuir para [trusted] falha na compilação:
let dados: Texto[Json][trusted] = rede.obter_json("https://api.github.com/...");
// -> AxiaProvenanceError: fluxo [untrusted] para contexto [trusted] bloqueado

// 2) Aplicar delta untrusted no DBSP sem TaintGuard é recusado:
estado.aplicar(parser.extrair_delta(bruto, fonte="untrusted"), gate.aprovar(delta));
// -> AxiaProvenanceError: Delta[untrusted] nao pode ser aplicado via fluxo_delta.aplicar

// 3) Em visões Portal, html_cru(untrusted) nunca compila:
html_cru(baixar_update());     // AxiaProvenanceError
texto_seguro(baixar_update()); // OK: sanitizado
```

</details>

---

## 📊 Placar Científico Auditado

> **Honestidade epistêmica:** todos os experimentos preservam dados brutos (`JSON`/`CSV`/`PNG`) em [`experimentos/`](experimentos/README.md). Resultados parciais ou negativos são publicados com o mesmo rigor dos confirmados.

### Marcos Recentes (v0.6.5 → v0.6.7)

| Experimento | Release | Escopo | Resultado | Artefato |
| :--- | :---: | :--- | :--- | :--- |
| **`EXP-037`** | `v0.6.7` | Forja Anti-Crash (`seek/readinto`, RAM Watchdog `75%`, FP16, `≤4T`) + `kimi_k31_axpkg65` | **3/3 PASS** · RSS **`50,86 MiB`** · Tier-0 `cos ≥ 0,9931` · `896` experts | [`conclusao.md`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md) |
| **`EXP-036`** | `v0.6.6` | Endurecimento Total: forja streaming real, `MX4Engine ≤ 200 MiB`, `/api/status < 50 ms`, DBSP, Mesh | **3/3 PASS** · `0` fallback sintético · CIM real | [`conclusao.md`](experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md) |
| **`EXP-035`** | `v0.6.5` | LocalForge Split `72 GiB`, `MXFP6/T-CSD` 0-MUL AVX2+WGSL, `SC-SLBF-Delta`, `Full-NullAblate-CoT`, Storage Livre | **8/8 PASS** · `0` bits divergentes no resume · `0-MUL` | [`conclusao.md`](experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md) |
| **`EXP-034`** | `v0.6.4` | Cofre DPAPI + `Segredo<T>` + Conectores GitHub/SonarCloud + `RepoEngineer` + Radar Proativo | **12/12** ataques bloqueados · **0/10** vazamentos | [`conclusao.md`](experimentos/EXP-034-connectors-repo-engineer/resultados/run_01/conclusao.md) |

### Portões Fundamentais (1–7)

| Portão | Status | Evidência Auditada |
| :--- | :---: | :--- |
| **1 — Camada Tropical-Ternária + Atrator** | **Parcial (2/4)** | [`EXP-002`](experimentos/EXP-002-atrator-hiperbolico-laco/): `B9` `36/36` e `C9` `3/3` confirmados; `A9`/`D9` refutados. `MUL=0`. |
| **2 — Mundo Real (AST + DAG ruidoso)** | **Em pesquisa** | [`EXP-002b`](experimentos/EXP-002b-mundo-real-ast-dag/): `run_03` `35,04×` / `4,40×`; `run_04` `34,30×` / `3,61×` (abaixo da meta). |
| **3 — Microkernel `Q16.16` 0-MUL AVX2** | **CONFIRMADO** | [`EXP-002c`](experimentos/EXP-002c-microkernel-nativo/resultados/run_06/resultado_exp002c_run_06.json): `0` MUL no assembly; **`41,94M q/s`** encode e **`1,05M q/s`** top-10 em 12T. |
| **4 — `Verbatim-Δ` + DBSP + TaintGuard** | **CONFIRMADO** | [`EXP-003`](experimentos/EXP-003-memoria-verbatim-delta/resultados/run_01/resultado_exp003_run_01.json): `25.000` turnos, recall **`100%`**, envenenamento **`100/100`** bloqueado, RSS `70,4 MB`. |
| **5 — Verificação ΔΦ (`Axia-Seed`)** | **CONFIRMADO** | [`EXP-004`](experimentos/EXP-004-verificacao-delta-phi/resultados/run_01/resultado_exp004_run_01.json): `0,00%` alucinação silenciosa (`200/200` OOD), economia System 2 **`89,88%`**. |
| **6 — `Axia-LM` Português Natural** | **CONFIRMADO** | [`EXP-005`](experimentos/EXP-005-axia-lm-linguagem-natural/resultados/run_01/resultado_exp005_run_01.json): `0,00%` alucinação, FRR **`0,00%`**, `40/40` ataques bloqueados. |
| **7 — `Axia-LM v2` (Composto + Código + Adversarial)** | **CONFIRMADO** | [`EXP-006 run_02`](experimentos/EXP-006-raciocinio-composto-e-chat/resultados/run_02/resultado_exp006_run_02.json): C1 `40/40`, C2 `30/30`, armadilhas `10/10`, p50 **`1,60 s`** (`5,33×`), RAM **`1,35 GB`**. |

<details>
<summary><b>Ver tabela completa dos Codecs Cognitivos (Gerações 1–4 · EXP-007 a EXP-022)</b></summary>

> **Nota:** medições em silício local AVX2 (`run_01`, `0-MUL`). A projeção analítica `2T em 200 MiB` está documentada em [`docs/teoria/08`](docs/teoria/08_arquitetura_pos_parametro_gen3_2t_200mib.md).

| Geração | Exp | Primitiva | 0-MUL `.s` | Destaque Medido (`run_01`) |
| :--- | :--- | :--- | :---: | :--- |
| Gen-1/2 | [`EXP-007`](experimentos/EXP-007-codec-ghp-banach/) | GHP-Banach (Wavelet 5/3 + FWHT + Golay) | `0` | `bpw 0.4542`, cosseno `0.8951`, Golay `2.14 KiB` L1 |
| Gen-1/2 | [`EXP-009`](experimentos/EXP-009-sheaf-cohomologia-e-rem-delta/) | Sheaf-⊢ H1 + REM-ΔW | `0` | AUROC `1.0`, p50 `7.2 µs`, esquecimento `0.00%` |
| Gen-1/2 | [`EXP-010`](experimentos/EXP-010-lie-carnot-lyndon/) | CLS-ΔΦ (Lie/Lyndon-Hall) | `0` | `rank 1023/1023`, `det=1`, `bpw 0.1885` |
| Gen-1/2 | [`EXP-011`](experimentos/EXP-011-eisenstein-kerdock-smux/) | EK-SMUX | `0` | `+3.403 dB`, AUROC `0.9959` |
| Gen-1/2 | [`EXP-012`](experimentos/EXP-012-borda-caos-e-gramatica-hopf/) | RPSP-ΔΦ + HOGW-ΔΦ | `0` | NARMA `98.8%/99.13%`, SLP `12.06 µs` (`26.8×` vs CSR) |
| Gen-3 | [`EXP-013`](experimentos/EXP-013-qcm-morph-e-sfo-j3/) | QCM-Morph + SFO-J3 | `0` | Singer `PG(2,32)` em `45,4 B`, Jordan resíduo `0` |
| Gen-3 | [`EXP-014`](experimentos/EXP-014-dems-trs-hopfield-sobol/) | DEMS-TRS | `0` | Recall `100%` com 10% ruído, Sobol `18,43×`, TRS `1,712×` |
| Gen-3 | [`EXP-015`](experimentos/EXP-015-bt-morse-vcm-e-6-niveis/) | BT-Morse-VCM | `0` | `0` violações em `200k` triplas, Morse `600×`, stall `0%` |
| Gen-3/4 | [`EXP-016`](experimentos/EXP-016-axia-forge-e-engine-nativo/) | Axia-Forge `.axpkg` + Engine C/AVX2 | `0` | `~511 tok/s`, `max_abs_diff = 0`, abliteration `≈1e-16` |
| Gen-4 | [`EXP-017`](experimentos/EXP-017-ltx-hoare-e-plexus-proof/) | LTX-Hoare + Plexus-⊢ | `0` | PUCT `9,7 ns`, Bloom `2 KiB` `0` FP, pico `171,9 MiB` |
| Gen-4 | [`EXP-018`](experimentos/EXP-018-az-nullgraph-fisher/) | AZ-NullGraph | `0` | Fisher `+55%`, `1.000` edições com deriva `0,0` |
| Gen-4 | [`EXP-019`](experimentos/EXP-019-hive-crdt-immuno/) | Hive-CRDT-Immuno | `0` | `128` nós, `45%` bizantinos, `0` forjadas, `0` leaks |
| Gen-4 | [`EXP-020`](experimentos/EXP-020-kan-efe-dialectic/) | Kan-EFE-Dialectic | `0` | LUT `256 B`, debate `100%`, deriva factual `0,000000` |
| Gen-4 | [`EXP-021`](experimentos/EXP-021-cic-hankel-rg/) | CIC-Hankel-RG | `0` | `10M` tokens em `≈16 MiB` RSS |
| Gen-4 | [`EXP-022`](experimentos/EXP-022-mls-diode-fovea-vcode-zero/) | MLS-Diode + Fovea-Aegis + VCode-Zero | `0` | `0,0000 bits` vazamento, `500/500` bloqueios, `0` MUL |

</details>

---

## 📁 Mapa do Repositório

| Diretório | Responsabilidade |
| :--- | :--- |
| [`axia_lang/`](axia_lang/) | Compilador `.ax`, verificador estático (`typechecker`, proveniência, capacidades lineares), compilador `Portal DBSP`, runtime e CLI (`axia`). |
| [`axia_forge/`](axia_forge/) | **LocalForge Anti-Crash:** `StreamingSafetensorsReader` (`seek/readinto`), `SystemRAMWatchdog`, `SC-SLBF-Delta` FP16, `SurgicalTier0` 0-MUL, `Full-NullAblate-CoT`. |
| [`axia_engine/`](axia_engine/) | **Motores 0-MUL:** `KimiV65HybridEngine` (`.axpkg-v6.5` Split), `MX4Engine`, kernels AVX2 (`csrc/`) e Vega 7 WGSL (`shaders/`), `StorageLayout`, `ChronoBoot`, `@excelencia`. |
| [`aria/`](aria/) | **Aria Studio (100% `.ax`):** [`aria_desktop.ax`](aria/app/aria_desktop.ax), [`aria_studio.ax`](aria/ui/aria_studio.ax), [`agente_aria.ax`](aria/core/agente_aria.ax), `orquestrador_threads.ax`, `aria_duet.ax`, `mesh_maquinas.ax`, `repo_engineer.py`, plugins e testes. |
| [`axia_connectors/`](axia_connectors/) | Cofre Windows DPAPI (`Segredo<T>`), GitHub, SonarCloud (`OraculoSARIF`) e registry plugável. |
| [`axia_mesh/`](axia_mesh/) | Transporte `MLS-Diode` (X25519 + BLAKE3 + ChaCha20-Poly1305) com rate-limit e identidade persistida. |
| [`axia_native/`](axia_native/) | Compilador auto-hospedado DDC (`Stage1 == Stage2`, `EXP-030`) e `PolyΔ` Q24.8 (`EXP-031`). |
| [`experimentos/`](experimentos/README.md) | Laboratório científico reproduzível (`EXP-001` a `EXP-037`) com integridade histórica preservada por SHA-256. |
| [`docs/`](docs/manifesto.md) | Manifesto, teoria formal (`01`–`12`), especificação da linguagem, radiografia de auditoria e Release Notes. |
| [`scripts/`](scripts/) | [`run_all_tests.py`](scripts/run_all_tests.py), [`check_readme_links.py`](scripts/check_readme_links.py), empacotadores e instaladores Windows. |

---

## 📜 Histórico de Releases

<details>
<summary><b>v0.6.6 — Operação Endurecimento Total (<code>EXP-036</code>) · <code>docs/RELEASE_NOTES_v0.6.6.md</code></b></summary>

- Forja streaming real `Safetensors` com `weight_map`, `--resume` BLAKE3, zero fallback sintético e `--ablate off`.
- `MX4Engine` integrado (`axia_mx4_0mul`) ≤ 200 MiB, `GatedDSATop2048` 0-MUL, KDA binário, `HotColdSplitReader` 2T, auditores MUL+DIV honestos.
- Lock do Portal liberado durante inferência (`/api/status < 50 ms`), DBSP persistente, `ChronoBoot` com restauração real, CIM NVMe/SATA real, Mesh rate-limit e identidade X25519 no DPAPI.
- Comando `forge-local-k31` compatível com `--layers 19-23` e `--storage-mode split`. Notas completas: [`docs/RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md).

</details>

<details>
<summary><b>v0.6.5 — Axia-LocalForge-K3.1 Split 72 GiB, MXFP6/T-CSD 0-MUL e Storage Livre (<code>EXP-035</code>)</b></summary>

- **Storage Livre multi-SSD** (`storage_paths.json`), detecção NVMe/SATA via CIM, margem 10% e migração transacional BLAKE3.
- Kernels `MXFP6/T-CSD` 0-MUL (AVX2 + Vega 7 WGSL), compressor `SC-SLBF-Delta` 3-Tier, `Full-NullAblate-CoT` reversível e runtime KDA double-buffer `6,00 MiB`.
- `EXP-035`: **8/8 portões**. Notas: [`docs/RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md).

</details>

<details>
<summary><b>v0.6.4 — Cofre DPAPI, Conectores GitHub/SonarCloud, RepoEngineer e Radar Proativo (<code>EXP-034</code>)</b></summary>

- `Segredo<T>` sobre Windows DPAPI (`0/10` vazamentos), `RepoEngineer` Manual/Automático com `Unico<MandatoUsuario>` e `ChronoBoot`, Radar Proativo com aprovação explícita (`12/12` ataques bloqueados). Notas: [`docs/RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md).

</details>

<details>
<summary><b>v0.6.3 → v0.4.0-alpha — Marcos Anteriores (DFlash2, MLS-Diode, Vega 7, Self-Hosting DDC, Geração 4–6)</b></summary>

- **`v0.6.3`** ([notas](docs/RELEASE_NOTES_v0.6.3.md)): `G_rms` RMSNorm-aware (`0,00%` router flip), `MX4Engine` batch `20,91×` prefill, `DFlash2` lossless (`5,38×`, [`EXP-032`](experimentos/EXP-032-dflash2-speculative-nvme/resultados/run_01/conclusao.md)) e `Axia-Mesh` MLS-Diode (`0,0000` bits vazamento, [`EXP-033`](experimentos/EXP-033-axia-mesh-mls-diode/resultados/run_01/conclusao.md)).
- **`v0.6.2`** ([notas](docs/RELEASE_NOTES_v0.6.2.md)): Vega 7 UMA real via `wgpu`/Vulkan 0-MUL, [`EXP-029d`](experimentos/EXP-029d-forge-proxy-real/resultados/run_02/conclusao.md) em pesos reais e kit nuvem [`EXP-029e`](docs/guia_forja_k31_nuvem.md).
- **`v0.6.1`** ([notas](docs/RELEASE_NOTES_v0.6.1.md)): Axia Nativa Self-Hosting DDC (`EXP-030`), `PolyΔ-WIT-Immune` (`EXP-031`) e `axia up`.
- **`v0.6.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.6.0-alpha.md)), **`v0.5.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.5.0-alpha.md)), **`v0.4.1-alpha`** ([notas](docs/RELEASE_NOTES_v0.4.1-alpha.md)), **`v0.4.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.4.0-alpha.md)): Geração 4–6, Design System editorial GPU-puro, Padrão `@excelencia`, Threads, Aria Duet e Axia-Forge v1.

</details>

---

## 🔍 Transparência & Requisitos

- **Estado atual:** pré-alpha **`v0.6.7`** — compilador, verificador formal, forja anti-crash, motores híbridos e Aria Studio são reais e continuamente testados (`392` testes automatizados), com ABI ainda sujeita a evolução até `v1.0`.
- **Requisitos:** Python `3.10+`, Windows x64 para DLLs AVX2 / DPAPI / WebView2 (fallbacks portáteis em Linux/macOS). Zero Electron, zero Node/npm.
- **Política de ativos:** zero pesos (`.gguf`, `.axpkg`, `.safetensors`, `.hot`, `.cold`), binários compilados ou tokens rastreados no Git.
- **Integridade histórica:** todos os resultados em `experimentos/EXP-001..036/resultados/` permanecem selados e intocados.

<p align="center">
  <sub>Axia · Aria Studio · Cálculo ΔΦ — 0-MUL, proveniência formal, engenharia local-first e ciência reproduzível.</sub>
</p>
