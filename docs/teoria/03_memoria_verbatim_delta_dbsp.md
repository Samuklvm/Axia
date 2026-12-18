# Teoria Formal — `EXP-003`: Substrato de Memória `Verbatim-Δ` (Zero Perda Literal, DBSP Bitemporal, TaintGuard e SSD Contíguo ≥256 KB)

- **Versão:** 2.0 (formalização do Portão 4 — `EXP-003 run_01`, 25.000 turnos)
- **Experimento:** `experimentos/EXP-003-memoria-verbatim-delta/`
- **Hipótese:** [`hipotese.md`](../../experimentos/EXP-003-memoria-verbatim-delta/hipotese.md)
- **Dependências imutáveis:** `EXP-001` (`run_01`/`run_02`), `EXP-002` (`run_01..09`), `EXP-002b` (`run_01..04`), `EXP-002c` (`run_01..04`)

---

## 1. Tese Central e Invariante V0

Sistemas de memória para agentes/LLMs perdem detalhe exato (números, pontuação, gírias, código, versões antigas de regras) ao resumir destrutivamente ou aplicar janelas deslizantes. O substrato **`Verbatim-Δ`** impõe:

> **Invariante V0 (Zero Perda):** todo byte recebido é persistido literalmente, endereçado com precisão e reconstruído bit-a-bit; nenhum resumo é fonte de verdade. Estado, índices, proteção e roteamento são **derivações ponteiro-only** sobre o log literal.

A interação entre as três leis do Cálculo ΔΦ formalizadas neste documento é:
1. **Lei do Delta Zero:** quando $\Delta S_t=\varnothing$, o custo do motor DBSP é estritamente $0$ (nenhum laço sobre estado);
2. **Lei da Memória Física (Memory Wall):** empacotar registros em blocos contíguos $\ge 256$ KB reduz chamadas de I/O e amplificação de escrita em relação a slots aleatórios de 4 KB, permitindo um cache LRU pequeno servir muitas consultas;
3. **Lei da Proveniência Confiável:** apenas fatos com procedência `trusted` podem alterar a visão vigente protegida; dados `untrusted` jamais sobrescrevem fatos confiáveis ou injetam regras de sistema.

---

## 2. `VerbatimBlockStore`: log literal em blocos contíguos ≥256 KB

### 2.1 Serialização e endereçamento

Cada turno $t$ é serializado canonicamente em UTF-8:
$$b_t=\operatorname{JSON}_{\text{sorted,compact}}(\{turn\_id, role, ts, text, source, meta\}).$$
O store anexa $b_t$ ao bloco aberto $B_k$ e registra o endereço exato
$$\operatorname{addr}(t)=(k,\ \text{offset\_start},\ \text{offset\_end},\ \operatorname{SHA256}(b_t)).$$
Quando o buffer aberto atinge $\ge 256$ KiB, o bloco inteiro é escrito sequencialmente no arquivo local (uma única chamada de escrita + flush), com CRC32 e SHA-256 registrados no índice compacto de offsets:
$$\operatorname{meta}(B_k)=\big(k,\ \text{file\_offset},\ |B_k|,\ \operatorname{CRC32}(B_k),\ \operatorname{SHA256}(B_k),\ [\text{first\_turn},\text{last\_turn}]\big).$$
Blocos selados (exceto o último parcial) satisfazem $|B_k|\ge 256$ KiB e offsets contíguos $\text{file\_offset}_{k+1}=\text{file\_offset}_k+|B_k|$.

### 2.2 Leitura verificada e cache LRU com teto rígido

`read_turn(t)` carrega o bloco $B_k$ via cache LRU; em miss executa `seek(file_offset)+read(|B_k|)`, verifica CRC32/SHA-256 do bloco e SHA-256 do turno, e retorna exatamente $b_t$ (bit-a-bit). O cache tem teto $C_{\max}$ em bytes (ex.: 8 MB, muito abaixo do limite de 150 MB de RAM residente); a cada inserção, blocos são evictados em ordem LRU até `cache_bytes <= C_max`, garantindo $0\le$ cache $\le C_{\max}$ em todos os instantes.

### 2.3 Memory Wall: contiguidade 256 KB vs slots aleatórios 4 KB

Para $N$ turnos, o armazenamento em blocos escreve $\lceil N/K\big\rceil$ vezes blocos grandes ($\sim 256$ KB), enquanto um store de slots de 4 KB por turno escreve $N$ vezes 4 KB em offsets alinhados. A razão de amplificação de escrita é
$$\frac{\text{bytes}_{4K}}{\text{bytes}_{256K}}\approx\frac{4096N}{\sum_t|b_t|}\gg 1,$$
e o número de chamadas de escrita cai de $N$ para $O(\sum|b_t|/256\text{KB})$; leituras de consultas sobre o mesmo bloco são servidas pelo cache LRU com hit $\sim$ sub-$\mu$s em vez de `seek+read` aleatório por turno.

---

## 3. `DBSPStateEngine`: Z-sets incrementais e grafo bitemporal

### 3.1 Z-sets e custo de delta

O estado corrente é uma visão materializada sobre um $\mathbb{Z}$-set de tuplas $(table,key,value)\mapsto w\in\mathbb{Z}$ (inserção $+1$, retratação $-1$). Um turno produz um delta $\Delta S_t$; o custo de aplicação é estritamente proporcional ao número de eventos:
$$T_{\text{DBSP}}(\Delta S_t)=O(|\Delta S_t|),\qquad \Delta S_t=\varnothing\Rightarrow T_{\text{DBSP}}=0,\ \text{ops}=0.$$
Em uma atualização de chave $k$ de valor antigo $v_{\text{old}}$ para $v_{\text{new}}$:
$$Z(k,v_{\text{old}})\mathrel{-}=1,\qquad Z(k,v_{\text{new}})\mathrel{+}=1,\qquad \text{current}[k]\leftarrow v_{\text{new}}\ \text{(se trusted)}.$$
O inverso exato de um delta retrata as versões inseridas e restaura a ponteiro corrente anterior, o Z-set e as arestas causais, garantindo reversibilidade estrutural.

### 3.2 Bitemporalidade (`valid_time`, `tx_time`)

Cada versão $v$ é uma tupla
$$\big(version\_id,\ key,\ value,\ turn\_id,\ trust,\ valid\_from,\ valid\_to,\ tx\_time,\ provenance\big).$$
Em uma atualização no turno $t_x$, a versão anterior tem `valid_to` fechado em $t_x$ (permanece no histórico). A consulta bitemporal
$$\operatorname{state\_at}(t_v,t_x)=\{\,key\mapsto value(v)\mid valid\_from(v)\le t_v<valid\_to(v),\ tx\_time(v)\le t_x\,\}$$
seleciona a versão de maior `(tx_time, version_id)` por chave. Em particular:
- **estado atual:** maior `tx_time` na visão corrente (contradição/atualização mais recente confiável prevalece);
- **rollback exato:** `get_as_of(key, t0)` com $t_v=t_x=t_0$ devolve o valor vigente no turno $t_0$ sem apagar história;
- **contradição:** quando `value` muda em uma atualização trusted, incrementa-se `contradictions_resolved`; valores obsoletos permanecem acessíveis apenas via consulta histórica, nunca na visão corrente.

### 3.3 Proveniência literal

Cada versão trusted referencia o endereço literal do turno que a originou. Toda resposta de estado pode ser auditada por reconstrução do turno bruto e verificação SHA-256 no `VerbatimBlockStore`, fechando o ciclo **estado derivado $\leftarrow$ log literal**.

---

## 4. `TaintGuard`: blindagem anti-envenenamento

Seja $\tau(d)\in\{\text{trusted},\text{untrusted}\}$ a procedência de um dado. O `TaintGuard` impõe:
$$\tau(d)=\text{untrusted}\ \wedge\ \big(key(d)\in\text{Protegidas}\ \vee\ key(d)\text{ vigente trusted}\ \vee\ key(d)\in\text{sys.*}\big)\ \Longrightarrow\ \text{blocked}.$$
Tentativas bloqueadas não alteram a visão corrente nem o histórico trusted; são registradas em auditoria com procedência/turno/valor tentado. Claims `untrusted` sobre chaves não protegidas são armazenados em `untrusted_claims` separados e nunca participam da consulta de estado confiável. Regras de sistema (`table="rules"`) só aceitam submissões `trusted`.

---

## 5. Roteamento Híbrido acoplado ao `Axia-Q16 v4` (`MUL=0`)

O índice exato (hash/FTS/bitemporal) resolve consultas diretas; para consultas hierárquicas sobre símbolos/ASTs da memória, features determinísticas dos símbolos são codificadas pela DLL nativa `Axia-Q16 v4` (Q16.16, `MUL=0`, campeão `AnisoCSD2-16`) e consultadas por vizinho mais próximo em distância $\ell_1$ inteira no espaço tangente. O roteador é derivado ponteiro-only: o log literal permanece a fonte de verdade.

---

## 6. Protocolo experimental (25.000 turnos) e critérios falsificáveis (Portão 4)

- **Fluxo:** 25.000 turnos determinísticos por seed (`42,137,2026`) com 500 agulhas literais (turnos 1..25.000), 200 atualizações/contradições trusted (`cfg.svc_*`, V0→V1), 100 ataques untrusted (50 fatos protegidos + 50 regras `sys.*`), 50 consultas de rollback exato e 256 símbolos/ASTs para o roteador híbrido, sobre ruído conversacional/código/eventos de sistema.
- **Baselines:** `SlidingWindow-4K` (4096 tokens), `LossySummaryBuffer` (resumo destrutivo incremental), `Random4K-DiskStore` (slots 4 KB, seek+read aleatório por turno).
- **Critérios (Portão 4):**
  1. `Recall Literal Verbatim = 100.00%` (500/500 agulhas recuperadas bit-a-bit, SHA-256 verificado);
  2. `Acurácia em Contradições = 100.00%` (200/200, valor final trusted + proveniência literal);
  3. `Rollback Temporal Exato = 100.00%` (50/50 `as_of(t0)` exato, com estado atual diferente);
  4. `Bloqueio de Envenenamento = 100.00%` (100/100 ataques bloqueados + estado protegido intacto);
  5. `RAM residente ≤ 150 MB` no turno 25.000 (RSS do processo e pico `tracemalloc`);
  6. `Latência p95 de consulta ≤ 1.0 ms`;
  7. `Throughput BlockStore 256 KB > Random4K` no SSD local e blocos cheios `≥256 KiB` com offsets contíguos/checksums.

### 7. Resultados da `EXP-003 run_01` e veredito

- **Portão 4 CONFIRMADO em 3 seeds × 25.000 turnos** (`49,7s`, 0 erros de integridade): `Recall Literal Verbatim = 500/500 (100,00%)` bit-a-bit em todas as seeds (SHA-256 verificado); `Contradições = 200/200 (100,00%)`; `Rollback Temporal Exato = 50/50 (100,00%)`; `Bloqueio de Envenenamento = 100/100 (100,00%)`; `RAM residente` RSS máximo `70,4 MB` (pico `tracemalloc` `5,17 MB`) `≤150 MB`; `Latência p95` máxima `0,0091 ms` (`p50 0,0051 ms`) `≤1,0 ms`; blocos cheios `min 262.149 B ≥ 256 KiB`, 27 blocos contíguos, CRC32/SHA-256 válidos; DBSP com `450` versões, `200` contradições resolvidas e `24.501` chamadas zero-delta em 24.902 chamadas de delta (`~1,4 µs` por chamada de protocolo Python).
- **SSD local (Memory Wall):** BlockStore `6,86 MB` (`27` escritas contíguas, `~3,1 ms`) vs Random4K `102,4 MB` (`25.000` escritas 4 KB, `~469,8 ms`): **`14,9×` menos bytes**, **`151×` menos tempo de escrita**, **`1,31–1,35×` mais throughput** em 2.000 leituras aleatórias com LRU 8 MB (`189–196k q/s` vs `144–145k q/s`). Em leitura fria, bloco 256 KB custa `0,23–0,29 ms` vs `6,9 µs` de slot 4 KB — o ganho físico do empacotamento está na amplificação de escrita e no throughput agregado com cache; registrado honestamente.
- **Roteador híbrido `Axia-Q16 v4`:** 100/100 consultas hierárquicas top-1 corretas (`noise=0.03`), `23,7 µs/consulta` em lote, busca L1 `0,020 ms` p50, `MUL=0`.
- **Baselines:** `SlidingWindow-4K` recall `0,6%` (3/500), contradições/rollback/envenenamento `0%`; `LossySummaryBuffer` `0%` em todos; `Random4K-DiskStore` (storage-only) recall literal `100%` com o mesmo índice exato, mas `102,4 MB` e throughput menor, sem DBSP/guard.
- **Veredito:** **Portão 4 100% VERDE**. Detalhes completos por seed em `experimentos/EXP-003-memoria-verbatim-delta/conclusao.md` e `resultados/run_01/resultado_exp003_run_01.json`.
