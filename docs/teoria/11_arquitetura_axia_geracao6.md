# Arquitetura Axia Geração 6 — `HermTT-Orbit-⊢`: 20T em `200 MiB` de RAM / `4,50 GiB` de Disco, Tri-Guarda `@cirurgico`, `MerkleABT-QType-ΔLens`, `UMA-WaveLUT-AV` e `ChronoBoot-SARIF-Ex`

> **Status:** especificação arquitetural e contrato de engenharia da Geração 6, integrada à **Mako Studio v0.5.0-alpha** como horizontes de projeto (`modelo_ativo = "Axia 20T"`, `modelo = "Axia 20T Pesquisa"`, `modo_cirurgico = true`, `ram_budget_mib ≤ 200`, `threads ≤ 6`, `igpu_uma = true`). A Geração 6 **não** substitui os mecanismos já validados das Gerações 1–5: ela os encapsula sob uma representação orbital de parâmetros, uma tripla guarda cirúrgica, um tipo quantitativo com lente de Δ sobre ABT de Merkle, um barramento unificado de memória para mídia e um boot cronológico auditável em SARIF.

---

## 0. Objetivo e restrições invioláveis

| Restrição | Valor / regra | Onde é aplicada |
| --- | --- | --- |
| Memória residente do organismo | **`≤ 200 MiB`** (`ram_budget_mib ∈ [32,200]`) | `mako_settings.json`, painel Motor & Hardware, `mesh_settings_resposta` |
| Pegada em disco do modelo orbital | **`4,50 GiB`** (`= 4.831.838.208 B`) | tabelas de órbitas em `.cache_models/` (fora do git) |
| Parâmetros efetivos do modelo | **`20T`** (`20 × 10¹²` entradas tensoras efetivas) | `HermTT-Orbit-⊢` |
| CPU | `Ryzen 5 5600GT (6c/12t)` — **`threads ≤ 6`** | clamp `1..6` em `PATCH /api/settings` |
| GPU | `Radeon Vega 7 (iGPU UMA)` — memória unificada, sem cópia explícita | `UMA-WaveLUT-AV`, toggle `igpu_uma` |
| Núcleo aritmético | **`0 MUL`** em laços quentes (LUT, shifts, máscaras, somas) | `Axia-VCode-Zero`, `Tri-Guarda @cirurgico` |
| Pesos no git | **proibido** commitar `.gguf`, `.safetensors`, `.axpkg`, `.bin` de modelo | `.gitignore`, `check_integrity.py` |
| Dados de teste | nunca tocar `.mako/` real | `conftest.py`, `mako/tests/conftest.py`, `scripts/run_all_tests.py` |
| Processos | zero `llama-server.exe` órfão | `llm.dormir()` no encerramento do app |

---

## 1. `HermTT-Orbit-⊢` — 20T parâmetros efetivos em 4,50 GiB com prova por núcleo

### 1.1 Contagem e orçamento de disco

- `4,50 GiB = 4,50 × 2³⁰ B = 4.831.838.208 B` (`≈ 38,65 Gbit`).
- Um tensor denso de `20 × 10¹²` parâmetros em `FP16` exigiria `40 TB` (`≈ 36,380 TiB`); a Geração 6 atinge a mesma capacidade **efetiva** com fator de compressão orbital de:

```text
20 × 10¹² entradas efetivas
────────────────────────── ≈ 4.139 entradas efetivas por byte armazenado
4,8318 × 10⁹ bytes
```

- A representação **HermTT-Orbit** decompõe cada tensor `W` em três fatores:

```text
W[out, in] = Σ_{r=1..R}  T_r[out-block]  ·  O_r[orbit]  ·  S_r[in-block]
```

  - `T_r` e `S_r` são **núcleos Tensor-Train de Hermite** (bases ortonormais de Hermite discretizadas em Q8/Q15, com índices de grau `0..d`); armazenam apenas coeficientes de baixa ordem.
  - `O_r` são **órbitas** de tabela `LUT` indexadas por endereço orbital `a ∈ [0, 2^b)`; cada endereço aponta para um símbolo quantizado (`int8`/`int4` empacotado). A ação de grupo `G = D_k × Z_{2^s}` (diedral × deslocamentos diádicos) expande um único símbolo armazenado em até `|G|` posições do tensor: `|G| = 2k · 2^s`. Com `b = 12` bits de endereço orbital, `k = 16`, `s = 7` (`|G| = 32 · 128 = 4.096`), cada byte armazenado gera `≈ 4.096` entradas efetivas — compatível com o fator `4.139` acima (a folga vem de metadados e cabeçalhos).
  - `⊢` (turnstile) é a **obrigação de prova por núcleo**: cada núcleo `(T_r, O_r, S_r)` publica um certificado `π_r` com (i) hash Merkle do núcleo, (ii) norma/energia Q15 limitada por LUT, (iii) ausência de `MUL` (atestado `Axia-VCode-Zero`), (iv) compatibilidade de forma e índice orbital. Nenhum núcleo é decodificado em produção sem `⊢` válido.

- **Contrato de disco (`4,50 GiB`):**

| Artefato em `.cache_models/` | Tamanho | Observação |
| --- | ---: | --- |
| Tabelas orbitais `O_r` (`int8`/`int4` empacotado) | `4,20 GiB` | maior parte do arquivo `.axpkg` / `.orbit` |
| Núcleos `T_r`, `S_r` (Hermite-TT Q15) | `0,24 GiB` | `R` ranks pequenos por bloco |
| Certificados `π_r` + índice Merkle + cabeçalho | `0,06 GiB` | verificação `⊢` em `O(log n)` |
| **Total** | **`4,50 GiB`** | `4,20 + 0,24 + 0,06 = 4,50` |

### 1.2 Contrato de RAM (`≤ 200 MiB`)

O modelo de 20T nunca é materializado inteiro em RAM. A execução usa **janela orbital paginada**:

| Componente da janela | RAM (MiB) | Estratégia |
| --- | ---: | --- |
| Cache quente de páginas orbitais (`256 KiB`/página) | `64,0` | LRU + leitura sequencial `mmap` |
| Espaço de trabalho de núcleos Hermite-TT (Q15) | `24,0` | buffers fixos por thread (≤ 6) |
| KV-cache fixo + embeddings quantizados (Q8) | `36,0` | tamanho fixo, sem crescimento dinâmico |
| Barramento `UMA-WaveLUT-AV` (anéis de mídia) | `28,0` | memória unificada APU, zero cópia |
| Núcleo algébrico + DBSP/Verbatim-Δ + registro Gen-5/6 | `16,0` | estado compacto persistido |
| Tri-Guarda + auditoria + folga de página | `32,0` | reserva para churn de páginas e picos |
| **Total** | **`200,0 MiB`** | `64 + 24 + 36 + 28 + 16 + 32 = 200,0` |

Cada acesso a símbolo orbital é `0-MUL`: o endereço orbital `a` é derivado de `(out-block, in-block, r)` por XOR/dobramento e máscara (`& (2^b − 1)`); a expansão pela órbita usa rotação de bits, reflexão de índice e deslocamento diádico (`>> s`) — apenas inteiros, sem multiplicação.

### 1.3 Invariantes

1. **Fidelidade de forma:** para todo tensor coberto, a expansão orbital reproduz exatamente `(out, in)` e o erro máximo de quantização Q15/Q8 fica dentro do limite declarado por `π_r`.
2. **Fechamento de disco:** a soma dos artefatos do modelo em `.cache_models/` é `≤ 4,50 GiB` (verificada por `ChronoBoot-SARIF-Ex`).
3. **Fechamento de RAM:** o pico da janela orbital + processo é `≤ 200 MiB` (`ram_budget_mib`); estouro aciona a barreira `ReverSymp-DCBF-pΔ` da Geração 5 e recusa novas páginas.
4. **Zero `MUL`:** todo laço quente de decodificação orbital e TT é auditado por `Axia-VCode-Zero` (0 opcodes `mul/imul/pmul/vpmul/vfmadd`).
5. **Prova antes do uso:** núcleo sem `π_r` válido nunca é decodificado; decodificação parcial é proibida.

### 1.4 Critérios de falsificação

- Um tensor de `20T` que exija mais de `4,50 GiB` de artefatos ou mais de `200 MiB` de pico residente invalida a alegação de orçamento.
- Qualquer instrução `MUL` em laço quente de decodificação invalida `0-MUL` e o selo `⊢`.
- Núcleo aceito sem certificado `π_r` ou com hash divergente invalida `HermTT-Orbit-⊢`.

---

## 2. Tri-Guarda `@cirurgico`

`@cirurgico` é o modo operacional cirúrgico da Geração 6: **menor diff possível, correção exata, reversível, zero edição colateral**. Toda ação em modo cirúrgico atravessa três guardas em série — e nenhuma delas pode ser contornada por outra:

### 2.1 Guarda 1 — `HermTT-Orbit-⊢` (prova de núcleo)

- Antes de carregar/executar qualquer núcleo orbital, valida `π_r` (hash Merkle, forma, energia Q15, atestado `0-MUL`).
- Em `@cirurgico`, apenas os núcleos estritamente necessários à cirurgia (correção pontual) são decodificados; o restante permanece selado.

### 2.2 Guarda 2 — `MerkleABT-QType-ΔLens` (tipos quantitativos e lente de Δ)

Definida na Seção 3; toda edição cirúrgica é tipada com graus quantitativos (linearidade de `ProvaPortao`, orçamento de RAM/threads, nível de taint) e a lente de Δ calcula exatamente o delta semântico entre ABT antes/depois. Edição cujo Δ tipado exceda o alvo cirúrgico é rejeitada antes de tocar o arquivo.

### 2.3 Guarda 3 — `ChronoBoot-SARIF-Ex` (cronologia e evidência)

Definida na Seção 5; registra a cronologia determinística da cirurgia (boot/check/aplicação/validação/pós-boot), mede latências e emite achados no formato **SARIF 2.1.0** quando qualquer invariante é violado. Em `@cirurgico`, todo achado de severidade `error` bloqueia o commit/promoção.

### 2.4 Contrato `@cirurgico`

| Regra | Descrição |
| --- | --- |
| `diff mínimo` | somente linhas estritamente necessárias à correção; proibido reformat/lint amplo |
| `alvo exato` | a edição deve ser localizada por `ΔLens` (nó ABT + arquivo + intervalo) |
| `reversível` | toda cirurgia gera checkpoint no DBSP/Verbatim-Δ antes de aplicar |
| `sem colateral` | nenhum arquivo fora do escopo do Δ pode ser tocado |
| `prova antes/depois` | `axia check` + testes direcionados + `Axia-VCode-Zero` + SARIF antes de concluir |
| `HITL preservado` | ações de Camada 2 da Geração 5 continuam exigindo aprovação explícita |

### 2.5 Realização v0.5

- `mako_settings.json`: `modo_cirurgico: true` (toggle `@cirurgico` na aba Motor & Hardware; `PATCH /api/settings {modo_cirurgico: bool}`), `anti_slop: true`, `ram_budget_mib`, `threads`, `igpu_uma`.
- `mako/core/registro.ax`: contrato de `reasoner` cita `Tri-Guarda @cirurgico` e `gen5=orquestrador_threads_v1,mako_duet_v1,mesh_maquinas_v1`.
- UI: seletor de modelo `Axia 20T` (`Orquestrador 20T · 200 MiB RAM / 4,50 GiB disco · Gen-6`) e `Axia 20T Pesquisa` (`Raciocínio profundo com Tri-Guarda @cirurgico`), com flyout dos 7 níveis de raciocínio (`Automático` .. `Máximo`).

### 2.6 Critérios de falsificação

- Cirurgia que altere arquivo fora do escopo do `ΔLens` invalida `@cirurgico`.
- Edição sem checkpoint reversível invalida a Tri-Guarda.
- Achado SARIF `error` não bloqueante invalida a Guarda 3.

---

## 3. `MerkleABT-QType-ΔLens`

### 3.1 ABT de Merkle

Uma **Abstract Binding Tree (ABT)** representa o programa/repo como árvore de nós ligados por variáveis (binders). Cada nó `n` tem hash:

```text
hash(n) = H( tag(n) ‖ hash(filho_1) ‖ … ‖ hash(filho_k) ‖ payload_n )
```

e a raiz Merkle `R` resume o estado estrutural. Editar uma folha custa `O(log n)` hashes; comparar duas versões `R_a, R_b` custa `O(log n)` para localizar os nós divergentes (caminho de prova Merkle).

### 3.2 Tipos quantitativos (`QType`)

Cada nó recebe um tipo quantitativo `QType = (τ, q, ℓ, c)`:

- `τ` — tipo estrutural (ex.: `ProvaPortao`, `Texto`, `Lista[Texto]`, `NúcleoOrbital`);
- `q` — grau quantitativo (ex.: `0..1` linearidade: `q = 1` uso exato; `q = 0` irrestrito; custo de recursos `c = (ram_mib, threads)`);
- `ℓ` — nível de segurança (`trusted | quarantined | untrusted`);
- `c` — orçamento de recursos consumido pelo nó (soma algébrica pelos filhos, clampada em `(200 MiB, 6 threads)`).

O typechecker já existente (`axia_lang/typechecker.py`) implementa a base: `ProvaPortao` linear (consumida exatamente uma vez), proveniência `[untrusted]` bloqueando `html_cru`/DBSP sem prova, anotações `@cpu.q16(mul=0)` e `@no_mul`. `QType` estende esse núcleo com os graus quantitativos e a checagem de orçamento por nó.

### 3.3 Lente de Δ (`ΔLens`)

A lente `ΔLens(R_a, R_b)` percorre a diferença entre duas raízes Merkle e devolve um conjunto mínimo de deltas:

```text
Δ = { (caminho, tipo_antes → tipo_depois, Δq, Δℓ, Δc, Δhash) }
```

Propriedades:

1. **Composição:** `ΔLens(A, C) = ΔLens(A, B) ∘ ΔLens(B, C)` (fechamento transitivo sobre caminhos comuns).
2. **Minimalidade:** nós com mesmo `hash` não são visitados (`Δ = ∅` ⇒ `R_a == R_b`).
3. **Segurança tipada:** qualquer `Δℓ` que promova `untrusted → trusted` sem `ProvaPortao` é marcado `violacao` e bloqueado.
4. **Orçamento:** `Σ Δc` deve manter `ram_mib ≤ 200` e `threads ≤ 6`; excesso é rejeitado pela Guarda 2.

### 3.4 Invariantes e falsificação

- Duas ABTs estruturalmente iguais com raízes diferentes (ou vice-versa) invalidam o esquema de hash.
- `ΔLens` que não detecte promoção `untrusted → trusted` invalida a lente.
- Edição sem `Δ` tipado (fora da lente) invalida `@cirurgico`.

---

## 4. `UMA-WaveLUT-AV`

### 4.1 Memória unificada da APU (iGPU UMA)

Na APU `Ryzen 5 5600GT + Radeon Vega 7`, CPU e iGPU compartilham o mesmo espaço físico de memória. `UMA-WaveLUT-AV` explora isso com:

- **Pool único (`28 MiB` do orçamento de 200 MiB):** buffers alocados uma única vez e mapeados por ambos os motores; zero cópia (`memcpy`) entre CPU e iGPU.
- **Anéis de onda (`wave rings`):** buffers circulares de tamanho fixo (`64 KiB` × `N` slots) para quadros de vídeo (`FluxoAV`), amostras de áudio (`Mimi-T3`) e características visuais (`Fovea-ΔFrame` / `Pixel-AXTree`).
- **Barreira por slot:** produtor/consumidor sincronizam por índices atômicos e máscara `& (N − 1)`; nunca há realocação em tempo de streaming.

### 4.2 `WaveLUT` (`0-MUL`)

- **Janelas e filtros:** tabelas de seno/cosseno Q15 (`256`–`4096` entradas), janelas de Hann/Hamming e bancos de filtros polifásicos endereçados por acumuladores de fase inteiros (`fase & máscara`, `>>` para interpolação linear).
- **Cor e tom:** LUTs de transferência (sRGB ↔ linear, WCAG de contraste `1.536 B` herdado de `Fovea-RVQ-Aegis`), LUTs de ganho/saturação em `uint8`.
- **Áudio:** LUT de afinação/BPM (Mimi-T3: timbre, acordes, BPM), envelopes e mixagem por somas/shifts.
- **Vídeo:** amostragem de quadros e descritores de movimento em inteiros; nenhum laço quente usa `MUL` — validado por `Axia-VCode-Zero`.

### 4.3 Invariantes

1. **Zero cópia:** N movimentos de quadros/amostras entre CPU e iGPU não geram alocações nem `memcpy` (contadores de cópia = 0).
2. **Orçamento fixo:** buffers do barramento nunca excedem `28 MiB`; pico global permanece `≤ 200 MiB`.
3. **Determinismo:** com a mesma semente e a mesma entrada, `WaveLUT` produz a mesma saída inteira (sem dependência de ponto flutuante não determinístico).
4. **0-MUL:** funções de janela/filtro/mixagem auditadas sem `MUL`.

### 4.4 Integração v0.5

- Aba **Integrações & Mídia**: toggles `FluxoAV` (`fluxoav_ativo`) e `Mimi-T3` (`mimi_t3_ativo`), persistidos em `mako_settings.json`.
- Menu `+` do composer: `Vídeo / YouTube (FluxoAV)` (“Assistir vídeo real com quadros e áudio”) e `Música / Áudio (Mimi-T3)` (“Ouvir timbre, acordes e BPM”), preparando o payload de mídia para o pipeline `UMA-WaveLUT-AV`.
- `mako_settings.json`: `igpu_uma: true` (aba Motor & Hardware); `modelo_ativo` com `Axia 20T` / `Axia 20T Pesquisa`.

### 4.5 Critérios de falsificação

- Qualquer `memcpy`/realocação no caminho de streaming invalida “zero cópia”.
- Pico de memória do barramento acima de `28 MiB` ou global acima de `200 MiB` invalida o orçamento.
- Opcode `MUL` em kernel de janela/filtro invalida `0-MUL`.

---

## 5. `ChronoBoot-SARIF-Ex`

### 5.1 Cronologia determinística de boot

`ChronoBoot-SARIF-Ex` define uma linha do tempo de inicialização com estágios ordenados e prazos:

| Estágio | Nome | Ação | Prazo alvo |
| --- | --- | --- | --- |
| `T0` | `guard` | validação de ambiente, `.mako/` e orçamento (`threads ≤ 6`, `ram_budget_mib ≤ 200`) | `≤ 20 ms` |
| `T1` | `settings` | leitura/validação de `mako_settings.json` (clamps e defaults) | `≤ 20 ms` |
| `T2` | `registry` | `inicializar_registro()`, plugins `.ax` verificados por `axia check` | `≤ 150 ms` |
| `T3` | `state` | abertura do DBSP/Verbatim-Δ, `inicializar_sessoes`, saneamento de mocks, seed Gen-5 | `≤ 150 ms` |
| `T4` | `portal` | compilação/cache por SHA-256 de `mako/ui/mako_studio.ax` e subida do servidor | `≤ 250 ms` |
| `T5` | `ready` | abertura da janela frameless (ou headless) e registro do ledger | `≤ 100 ms` |

Cada estágio emite um registro `(estagio, inicio, duracao, ok, detalhe)`; o ledger é anexado ao relatório de boot e pode ser inspecionado em `+ → Sistema & RAM` (métricas do Portal-DBSP e RAM em tempo real).

### 5.2 Exportação SARIF 2.1.0

Violações de qualquer guarda ou orçamento são emitidas como `results[]` SARIF com `ruleId` estável:

| `ruleId` | Significado | Severidade |
| --- | --- | --- |
| `AXIA-ORBIT-001` | núcleo orbital sem certificado `π_r` válido | `error` |
| `AXIA-ORBIT-002` | orçamento de disco (`> 4,50 GiB`) ou RAM (`> 200 MiB`) excedido | `error` |
| `AXIA-VCODE-ZERO` | opcode `MUL` encontrado em laço quente | `error` |
| `AXIA-QTYPE-TAINT` | promoção `untrusted → trusted` sem `ProvaPortao` | `error` |
| `AXIA-CIRURGICO-DIFF` | edição fora do escopo do `ΔLens` ou não reversível | `error` |
| `AXIA-BOOT-STAGE` | estágio de boot fora do prazo ou com falha | `warning`/`error` |
| `AXIA-UMA-COPY` | cópia CPU↔iGPU ou excesso de buffer `UMA-WaveLUT-AV` | `error` |

O SARIF é determinístico (ordem estável de regras/resultados, sem timestamps voláteis no corpo das mensagens) para permitir diff e gate de CI (`error` ⇒ bloqueia).

### 5.3 Integração v0.5 (o que já está operacional)

- `inicializar_sessoes` executa o saneamento seguro de sessões mock antes de qualquer leitura de UI; o app headless valida os estágios `T2`–`T4` (plugins, DBSP, portal) em todos os testes de fumaça.
- A UI exibe `Modelo: <gguf>` e o perfil do Reasoner (Compacto/Inteligente) com o comando de download opcional; a atualização automática (`/api/update/check`, `/api/update/apply`) valida allowlist de assets oficiais e SHA-256 antes de instalar.
- O painel `+ → Módulos & Updates` lista os 5 slots, os Cérebros Locais (`.axpkg & Abliterated`) e os comandos de ativação/bench.

### 5.4 Critérios de falsificação

- Dois boots com o mesmo estado produzindo cronologias não determinísticas (ordem ou decisões divergentes) invalidam `ChronoBoot`.
- Achado `error` emitido mas não bloqueado invalida o gate SARIF.
- Regra de orçamento não detectando excesso de `200 MiB`/`4,50 GiB` invalida `AXIA-ORBIT-002`.

---

## 6. Painel de orçamento consolidado Gen-6

| Recurso | Limite | Alocação Gen-6 | Mecanismo de controle |
| --- | ---: | --- | --- |
| RAM residente | `200,0 MiB` | `64` cache orbital + `24` TT + `36` KV/embeddings + `28` UMA mídia + `16` núcleo/estado + `32` guarda/folga | `DCBF` + `AXIA-ORBIT-002` |
| Disco do modelo orbital | `4,50 GiB` | `4,20` órbitas + `0,24` TT + `0,06` certificados | `AXIA-ORBIT-002` |
| Threads de CPU | `≤ 6` | 6 lógicos (3 físicos) | clamp `PATCH /api/settings` |
| Parâmetros efetivos | `20T` | `4.139` entradas efetivas por byte orbital | `HermTT-Orbit-⊢` |
| Cópias CPU↔iGPU | `0` | anéis UMA fixos | `AXIA-UMA-COPY` |
| Opcodes `MUL` em laços quentes | `0` | LUT/shifts/máscaras | `AXIA-VCODE-ZERO` |

### 6.1 Limites honestos da entrega v0.5.0-alpha

A v0.5.0-alpha entrega **toda a camada operacional da Geração 5** (Orquestrador de Threads, Mako Duet, Axia-Mesh, 7 abas de configurações, Design System Preto Obsidiana + Ciano Suave) e **os contratos, flags, modelos de UI e documentação normativa da Geração 6**. Os artefatos de pesos orbitais de 20T (`4,50 GiB`) não fazem parte do repositório (e nunca podem ser commitados); `HermTT-Orbit-⊢`, `MerkleABT-QType-ΔLens`, `UMA-WaveLUT-AV` e `ChronoBoot-SARIF-Ex` ficam especificados como metas verificáveis com critérios de falsificação explícitos. Nenhuma alegação de benchmark de 20T real é feita nesta versão.

---

## 7. Referências internas

- `docs/teoria/08_arquitetura_pos_parametro_gen3_2t_200mib.md`
- `docs/teoria/09_arquitetura_axia_geracao4.md`
- `docs/teoria/10_arquitetura_axia_geracao5.md`
- `docs/arquitetura/09_formato_axpkg_e_engine.md`
- `mako/core/registro.ax`, `mako/core/agente_mako.ax`, `mako/core/mesh_maquinas.ax`
- `mako/ui/mako_studio.ax` (seletor de modelo, flyout de raciocínio, aba Motor & Hardware)
- `axia_lang/typechecker.py` (`@no_mul`, `@cpu.q16(mul=0)`, `ProvaPortao`), `axia_engine/`, `axia_forge/`
- `experimentos/EXP-016-axia-forge-e-engine-nativo/`, `experimentos/EXP-022-mls-diode-fovea-vcode-zero/`
