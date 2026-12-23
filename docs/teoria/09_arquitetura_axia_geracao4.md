# Arquitetura Axia Geração 4 — Núcleo Agêntico, Organismo Global `200,0 MiB` e a Demolição das 4 Muralhas

> **Status:** formalização teórica e validação experimental local em `EXP-017`..`EXP-022` (`resultados/run_01/`). A Geração 4 estende a arquitetura pós-parâmetro da Geração 3 (`docs/teoria/08_...`) com um **núcleo agêntico verificável**, um **organismo global com orçamento fechado**, quatro mecanismos para derrubar as muralhas de escala/privacidade/percepção/verificação e um **auditor estático de ausência de `MUL`** (`Axia-VCode-Zero`) que amarra todo o silício ao contrato `0-MUL`.

---

## 0. Orçamento fechado do organismo global — `200,0 MiB`

O organismo Axia Geração 4 (Mako Studio + enxame de agentes + memória + codecs) opera dentro de um envelope fixo de **`200,0 MiB`** de memória residente, independente do modelo conectado:

| Componente do organismo | Orçamento | Base / contrato |
| --- | ---: | --- |
| **Embrião algébrico** (`QCM-Morph` + `SFO-J3`, Gen-3) | `44,0 MiB` | `EXP-013`; semente + estrutura de incidência |
| **Cache Quente paginado** (`256 KiB` × páginas) + **Memória Verbatim-Δ/DBSP** | `62,0 MiB` | `EXP-003`, `EXP-015`, `EXP-016`; LRU e blocos contíguos |
| **Runtime neural / KV / L2-Morph** (Axia Engine nativo) | `44,0 MiB` | `EXP-016`; Q8_EMBED, KV-cache fixo, LUTs |
| **Enxame LTX-Hoare / Plexus-⊢ / Hive-CRDT** | `32,0 MiB` | `EXP-017`, `EXP-019`; trajetórias, provas, CRDTs |
| **Fovea-RVQ-Aegis + MLS-Diode + VCode-Zero** | `10,0 MiB` | `EXP-022`; LUT WCAG `1,5 KiB`, células `64 B`, auditoria |
| **Folga de segurança / picos de página** | `8,0 MiB` | reserva para churn e rajadas de streaming |
| **Total** | **`200,0 MiB`** | `44 + 62 + 44 + 32 + 10 + 8 = 200,0` |

> Em `EXP-017`, o enxame LTX-Hoare aloca `200,0 MiB` nominais em 7 papéis (`Planner 24`, `Prover 28`, `Memória 44`, `Córtex 36`, `Sandbox 32`, `Auditor 20`, `Buffer 16`) e o pico simulado em 200 passos permanece `≤ 200,0 MiB`.

---

## 1. Núcleo Agêntico & Organismo Global

### 1.1 `LTX-Hoare` — verificador leve de trajetórias com PUCT diádico e CUSUM inteiro (`EXP-017`)

- **PUCT diádico `0-MUL`:** a exploração `c·P·sqrt(N)/(1+n)` é calculada com `clz` + LUT de 16 entradas (`LTX_LUT16`) + soma de deslocamentos (`ltx_puct_dyadic`/`ltx_puct_batch`). Em `EXP-017`: `~9,7 ns/chamada`, correlação `> 0,99` com PUCT em ponto flutuante.
- **Detector CUSUM inteiro:** `S_t = max(0, S_{t-1} + obs_t - drift)`; alarme quando `S_t ≥ threshold`. Em 200 trajetórias de 200 passos com mudança no passo 100, `0` falsos alarmes e atraso médio de detecção `≈ 2,3` passos (`0-MUL`).
- **Classificador Bloom-4-gram INT8 (`2 KiB`):** filtro de `16.384` bits com 4 sondas por 4-grama, operações apenas de shift/XOR/AND. Em `EXP-017`: latência `≈ 0,0023 ms` por consulta (`< 2 ms`, disparo web automático), detecta `6/6` copycats SEO com `0` falsos positivos em benignos.
- **Copy-Aware LogOdds-TD (`0-MUL`):** atualização inteira de log-odds `TD = reward + target/4 - pred`, desconto de `25%` quando `copy_flag=1`; em 200 trajetórias × 200 passos mantém calibração estável sem multiplicação.
- **Hoare-style:** cada passo do enxame registra pré-condição (orçamento/taint), efeito (delta no DBSP) e pós-condição (auditoria Sheaf-⊢/VCode-Zero); a linha do tempo colapsável da Mako expõe os passos sem vazar notas internas no texto.

### 1.2 `Plexus-⊢` — malha de provas conectivas (`EXP-017`, `EXP-019`)

- Certificados de bloco/prova formam uma **rede Plexus**: cada nó publica `(id, root_anterior, hash_conteúdo, assinatura, quórum)`; a prova só é aceita com **quórum > 50%** de assinaturas válidas e verificação de encadeamento.
- **Invariantes:** (i) `roots == 1` entre nós honestos; (ii) `0` provas forjadas aceitas; (iii) barreira `zero-leak` bloqueia 100% de dados `untrusted` tentando cruzar para `trusted`; (iv) auditoria `Sheaf-⊢` + `Axia-VCode-Zero` como portão final.
- Em `EXP-019` sob até `45%` de nós bizantinos: `roots_unique = 1`, `forged_accepted = 0`.

### 1.3 `AZ-NullGraph` — self-play Fisher + projeção de espaço nulo CSD-3/Q8 (`EXP-018`)

- **Self-play Fisher:** a política de edição escolhe o braço que maximiza a informação de Fisher `4p(1−p)`; com `p` bimodal (`beta(0,35;0,35)`) o ganho médio de informação é `≈ 1,55×` vs. estático e `≈ 1,50×` vs. AZR em 200 rodadas.
- **Projeção de espaço nulo `0-MUL`:** edições no espaço nulo (dimensão `24` em `256`) são codificadas em **CSD-3** (dígitos `{-1,0,+1}` não adjacentes) e aplicadas por soma de deslocamentos (`dyadic_mul`, `apply_csd3_nullspace`, AST com `0` nós `Mult`). Em `1.000` edições, deriva relativa máxima `= 0,0` (reconstrução exata dos coeficientes inteiros) contra referência `Q8`.
- **Fusão federada Single-Ridge:** clientes enviam apenas `G_c = X_cᵀX_c` e `b_c = X_cᵀy_c`; o servidor resolve `(ΣG_c + λI)w = Σb_c`, matematicamente idêntico ao pooled ridge e sem colapso mesmo com clientes não-IID pequenos (`MSE fused/pooled = 1,000`; média local ingênua degrada `≈ 2,5×`).

### 1.4 `Hive-CRDT-Immuno` — enxame autoimune (`EXP-019`)

- **`BPC-Lattice SEC`:** lattice de blocos com certificados `SEC` e quórum > 50%; nós honestos convergem para uma única raiz mesmo com `30%` de churn por época e até `45%` de bizantinos (`128` nós virtuais, `40` épocas).
- **Plumtree + peer-scoring:** broadcast em árvore com reparos limitados; `RMR` médio `≈ 0,41` (`≤ 0,60`) e máximo `≈ 0,44`; nós preguiçosos são isolados pelo score.
- **Quarentena Ville SAVI `0-MUL`:** e-process inteiro `e ← e + (e>>1) + 1` com evidência ou `e ← max(1, e − (e>>2))` sem evidência; `threshold = 16·2¹⁶`. Detecta `100%` dos nós bizantinos simulados com `0` quarentenas falsas de honestos (`0` operadores `*` na função auditada).
- **Barreira zero-leak:** todo dado com taint `untrusted` é bloqueado na fronteira (`leaked = 0` em `1.024` tentativas por época).

---

## 2. A Demolição das 4 Muralhas

### 2.1 Muralha 1 — Dialética e Complexidade: `Kan-EFE-Dialectic` (`EXP-020`)

- **Casamento de subgrafos em bitsets `0-MUL`:** adjacências como `int` bitsets; backtracking usa apenas `&`, `>>`, `bit_count`; em grafo aleatório de `48` nós encontra `864` casamentos de `4`-ciclo (consistente com `108` ciclos × `8` rotulações) em microssegundos.
- **Extensão de Kan:** para poset `B` (6 objetos) e subcategoria `A` (4 objetos) com `F`, calcula `LKan(b) = colim_{a≤b} F(a)` e `RKan(b) = lim_{b≤a} F(a)`, preservando `F` em `A` e a naturalidade monótona (propriedade universal verificada).
- **`do-EFE` com LUT de entropia `256 B` (`0-MUL`):** `score(a) = Σ_i LUT[(s_i + a + i) mod 256]`; AST sem `Mult`; `500` consultas × `8` intervenções com latência de microssegundos.
- **Debate ASPIC+ Prover-Estimator:** `100` debates com argumentos pró/contra e força latente; estimador acerta `100%` no cenário controlado (piso de aceitabilidade grounded).
- **Bradley-Terry ortogonal `132 B`:** `12` itens → `66` pares em `int16` = `132` bytes; projeção sobre `2` direções factuais unitárias (eixos de pares) zera esses componentes → `deriva factual = 0,000000`; concordância de ranking `> 90%`.

### 2.2 Muralha 2 — Escala de Contexto: `CIC-Hankel-RG` (`EXP-021`) — `10M–100M` tokens em `38–48 MiB`

- **CIC-3 `0-MUL`:** três integradores e três comb com dizimação por `2^s` e deslocamento final `>> 3s` (`cic3_decimate`), equivalência exata com referência Python para `s = 1, 2, 3`.
- **Dipole Sketch `4 × 65.536`:** `262.144` contadores `int32` (`1,0 MiB`); atualização com 4 índices derivados de `xorshift` + shifts/XOR (sem `MUL`); estimativa **Count-Mean-Min** `min(c_i) − (Σc_i >> 18)`.
- **Fluxo real:** `10.000.000` tokens processados em worker mínimo (`stdlib + ctypes`, sem numpy) com **RSS/pico `≈ 16 MiB ≤ 48 MiB`**; `100.000` ruídos de flood deslocam as estimativas dos heavy hitters em apenas `≤ 2` unidades; drill-down literal **Verbatim-Δ** atinge erro relativo máximo `≈ 0,001%`.
- **Escala `10M–100M`:** o mesmo layout de `1 MiB` + offsets cabe nos `38 MiB` do orçamento de memória cognitiva da Geração 4, processando até `100M` tokens em streaming sem crescimento de RSS (o worker mantém apenas o chunk corrente).

### 2.3 Muralha 3 — Privacidade e Borda: `MLS-Diode-QUIC` (`EXP-022`)

- **Colmeia Privada E2EE + Diodo:** mensagens MLS cifradas fim-a-fim; o **Diodo** é unidirecional no nível de dados (apenas células de saída), eliminando canais de resposta.
- **Células fixas `64 B / 20 ms`:** `1.000` células de tamanho e intervalo constantes; para `64` segredos auditados, a entropia dos observáveis tamanho/intervalo é `0` e a **informação mútua vazada é `0,0000 bits`** (um baseline ingênuo de tamanhos variáveis vazaria entropia `> 0`).
- **Borda ARM64 NEON:** o contrato de padding é idêntico em NEON/AVX2 (operações de cópia/LUT sem ramificação dependente de segredo); o kernel de referência permanece sem `MUL`.

### 2.4 Muralha 4 — Percepção, Interface e Verificação: `Fovea-RVQ-Aegis` + `Axia-VCode-Zero` (`EXP-022`)

- **Filtro perceptual WCAG LUT `1,5 KiB` (`MUL=0`):** `6` tabelas de `256` bytes (`1.536 B`): luminância linearizada, limiar de contraste WCAG (4,5:1 / 3:1), razão de contraste, opacidade/oclusão, confiança de proveniência CaMeL IFC e legibilidade tipográfica.
- **Quatro portões:** (1) contraste WCAG via LUT; (2) legibilidade/tamanho mínimo; (3) oclusão/overlay/opacidade; (4) CaMeL IFC (untrusted não aciona ação/egresso). Em `500` ataques visuais/Conartist modelados (4 famílias × 125), **`500/500` bloqueados (`100%`)**, com **`100/100`** benignos aprovados e `0` nós `Mult` na função dos portões.
- **Pixel-AXTree, Mimi-T3 e RVQ:** a árvore de pixels (`Pixel-AXTree`) indexa regiões de UI para auditoria perceptual; o codec neural Mimi-T3 + RVQ fica no lado de mídia (fora do núcleo `0-MUL`), enquanto os portões de segurança são determinísticos e auditáveis.
- **`Axia-VCode-Zero`:** auditor estático que varre IR e assembly `.s` em busca de opcodes `mul/imul/pmul/vpmul/vfmadd`; auto-teste detecta `3/3` opcodes `MUL` em IR sujo e aprova IR limpo; varredura dos kernels do repositório (`EXP-013..017`, `EXP-021`, `EXP-022`, `Axia Engine`) → **`0` opcodes `MUL`** em `≈ 19` arquivos `.s` auditados.

---

## 3. Integração na Mako Studio (`mako/core/registro.ax`)

Os 5 slots evolutivos permanecem (`cortex`, `reasoner`, `memoria`, `codec`, `ferramentas`) e os contratos anunciam os módulos Gen-4 validados:

- `cortex`: `bloom_int8_web_lt2ms` (classificador Bloom-4-gram INT8, `2 KiB`, `< 2 ms`, disparo web automático), `logodds_td_copyaware` (Copy-Aware LogOdds-TD `0-MUL`), `az_nullgraph_v1`.
- `reasoner`: `ltx_hoare_v1`, `plexus_proof_v1`, `az_nullgraph_v1`, `kan_efe_v1`, `cic_hankel_v1`, `fovea_rvq_v1`, `mls_diode_v1`, `axia_vcode_zero` (além de `engine=axia_engine_native;axpkg=v1;EXP-016`).
- `memoria`: `hive_crdt_immuno_v1`, `kan_efe_dialectic_v1`, `cic_hankel_rg_10m_v1`, `bt_profile_132b` (perfil pessoal ortogonal Bradley-Terry `132 B`, deriva factual `0,000000`).
- `codec`: `axia_vcode_zero`, `mls_diode_cell64b20ms`, `fovea_wcag_lut_1536b`, `bt_profile_132b`.
- `ferramentas`: `plexus_proof_v1`, `hive_crdt_immuno_v1`, `kan_efe_dialectic_v1`.

O catálogo `gen4_catalogo()` e a verificação `verificar_integracao_gen4()` ficam disponíveis no `.ax`, e a tela de novidades da Mako exibe as notas da Release em 4 idiomas.

---

## 4. Matriz de evidências e limites de validade

| Arquitetura | Experimento | Evidência medida (`run_01`) | Limite honesto |
| --- | --- | --- | --- |
| `LTX-Hoare` + `Plexus-⊢` | `EXP-017` | PUCT `~9,7 ns/chamada`; CUSUM atraso `~2,3`, `0` FA; Bloom `2 KiB`, `~0,0023 ms`, `6/6` copycats; LogOdds 200×200 | Simulação; córpus Bloom pequeno |
| `AZ-NullGraph` | `EXP-018` | Fisher `+55%` info; CSD-3 `0` MUL, `1000` edições, deriva `0`; fused/pooled `1,000` | Espaço nulo sintético |
| `Hive-CRDT-Immuno` | `EXP-019` | `128` nós, `30%` churn, `45%` bizantinos, `roots=1`, `0` forjadas, RMR `~0,41`, Ville `100%`, `0` leaks | Modelo de rede local em memória |
| `Kan-EFE-Dialectic` | `EXP-020` | `864` matches; Kan OK; LUT `256 B` `0` MUL; debate `100%`; BT `132 B`, drift `0,0` | Grafos/debates sintéticos |
| `CIC-Hankel-RG` | `EXP-021` | `10M` tokens, `rss/peak ≈ 16 MiB`, `0` MUL, erro drill `0,001%`, flood shift `≤ 2` | Worker single-thread; escala 100M projeta mesmo RSS |
| `MLS-Diode-QUIC` | `EXP-022` | células `64 B/20 ms`, `0,0000 bits`; baseline variável `>0` | Canal side-channel modelado, não rádio real |
| `Fovea-RVQ-Aegis` | `EXP-022` | LUT `1536 B` `0` MUL; `500/500` ataques, `100/100` benignos | Ataques visuais modelados deterministicamente |
| `Axia-VCode-Zero` | `EXP-022` | IR sujo `3/3` detectado; `0` MUL em ~19 `.s` | Cobre artefatos auditados, não código nativo futuro |

### 4.1 Critérios de falsificação

1. Qualquer instrução `MUL` em laços quentes de kernel novo invalida `Axia-VCode-Zero` para aquele artefato.
2. `roots > 1` entre honestos, prova forjada aceita ou vazamento `untrusted→trusted` invalidam `Plexus-⊢`/`Hive-CRDT-Immuno`.
3. Informação mútua `> 0` no canal de células fixas invalida `MLS-Diode-QUIC`.
4. Falso negativo ou falso positivo nos portões Fovea sob os 500 ataques/100 benignos invalida `Fovea-RVQ-Aegis`.
5. Estouro do orçamento `200,0 MiB` no organismo global invalida o contrato de memória fechada.

---

## 5. Referências internas

- `docs/teoria/08_arquitetura_pos_parametro_gen3_2t_200mib.md`
- `docs/arquitetura/09_formato_axpkg_e_engine.md`
- `experimentos/EXP-017-ltx-hoare-e-plexus-proof/`
- `experimentos/EXP-018-az-nullgraph-fisher/`
- `experimentos/EXP-019-hive-crdt-immuno/`
- `experimentos/EXP-020-kan-efe-dialectic/`
- `experimentos/EXP-021-cic-hankel-rg/`
- `experimentos/EXP-022-mls-diode-fovea-vcode-zero/`
- `mako/core/registro.ax`, `mako/core/agente_mako.ax`, `mako/ui/mako_studio.ax`
