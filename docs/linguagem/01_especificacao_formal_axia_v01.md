# Especificação Formal Executável — Linguagem Axia v0.1 (`Cálculo ΔΦ`)

> **Status:** especificação executável v0.1 (2026-12-18), derivada das lições reais de `EXP-001` a `EXP-005` (Portões 1–6).
> **Princípio:** superfície legível como Python/Swift; semântica cirúrgica no hardware quando anotada (`Tipo[Geometria] @ Recurso` + proveniência nativa + capacidades).
> **Escopo:** gramática mínima, sistema de tipos com 3 eixos + proveniência, primitivas nativas mapeadas 1-para-1 para o silício/órgãos já validados (`axia_q16_v5.dll`, `Verbatim-Δ`, DBSP, Portão ⊢, ponte LLM local) e 3 programas `.ax` completos de exemplo.

---

## 1. Gramática EBNF mínima

A gramática cobre o subconjunto executável v0.1: declarações de topo, tipos anotados, funções puras/efetivas, controle curto, chamadas de primitivas nativas e anotações de hardware/recurso. Comentários são `//` até o fim da linha.

```ebnf
programa      = { declaração } EOF ;

declaração    = importação | decl_tipo | decl_const | decl_função ;

importação    = "importar" caminho [ "como" ID ] ";" ;
caminho       = ID { "." ID } [ "." "{" ID { "," ID } "}" ] ;
decl_tipo     = "tipo" ID "=" expr_tipo ";" ;
decl_const    = "const" ID ":" expr_tipo "=" expr ";" ;
decl_função   = { anotação } "fn" ID "(" [ parâmetros ] ")" [ "->" expr_tipo ] bloco ;

parâmetros    = parâmetro { "," parâmetro } ;
parâmetro     = ID ":" expr_tipo ;
anotação      = "@" ID [ "(" [ argumentos ] ")" ] ;

// ---- Tipos: 3 eixos (Tipo[Geometria] @ Recurso) + proveniência nativa ----
expr_tipo     = ID [ "[" argumentos_tipo "]" ] [ "[" proveniência "]" ]
                { "@" recurso } ;
argumentos_tipo = argumento_tipo { ";" argumento_tipo } ;
argumento_tipo  = expressao_geom | argumento_nomeado ;
expressao_geom  = ID [ "[" argumentos ] "]" ;
proveniência    = "trusted" | "untrusted" ;
recurso         = ID { "." ID } [ "(" [ argumentos ] ")" ] ;

// ---- Blocos e comandos ----
bloco         = "{" { comando } "}" ;
comando       = decl_var | atribuição | se | para | retorne | expressão_stmt ;
decl_var      = ("let" | "mut") ID [ ":" expr_tipo ] "=" expr ";" ;
atribuição    = caminho "=" expr ";" ;
se            = "se" expr bloco [ "senao" ( se | bloco ) ] ;
para          = "para" ID "em" expr bloco ;
retorne       = "retorne" [ expr ] ";" ;
expressão_stmt = expr ";" ;

// ---- Expressões ----
expr          = lógica ;
lógica        = comparação { ("e" | "ou" | "==" | "!=") comparação } ;
comparação    = soma { ("<" | ">" | "<=" | ">=") soma } ;
soma          = termo { ("+" | "-") termo } ;
termo         = fator { ("*" | "/" | "%") fator } ;   // proibido em regiões @cpu.q16(mul=0)
fator         = ("-" | "!") fator | primária ;
primária      = literal | caminho | chamada | "(" expr ")" | lista | registro ;
chamada       = caminho "(" [ argumentos ] ")" ;
argumentos    = argumento { "," argumento } ;
argumento     = ID ":" expr | argumento_posicional ;
argumento_posicional = expr ;
lista         = "[" [ expr { "," expr } ] "]" ;
registro      = "{" [ ID ":" expr { "," ID ":" expr } ] "}" ;

literal       = NÚMERO | TEXTO | "true" | "false" | "untrusted" | "trusted" ;
```

**Convenções léxicas:** `ID` em `[A-Za-z_][A-Za-z0-9_]*`; `TEXTO` entre aspas duplas com escapes; `NÚMERO` inteiro/decimal com sufixo opcional `s`/`ms`/`KiB`/`MiB`/`GB`; `@` inicia anotações de recurso ou hardware; `//` comentários de linha.

### 1.1 Complexidade progressiva

- **Superfície (sem anotações):** um programa `.ax` parece Python/Swift legível (`let`, `fn`, `para ... em`, tipos inferidos).
- **Cirúrgico (com anotações):** `@cpu.q16(mul=0)`, `@cpu.avx2`, `@ssd.bloco(256KiB)`, `@dbsp.bitemporal`, `@llm.local(...)` fixam o contrato de hardware/recurso e disparam verificações estáticas adicionais (ex.: proibição de `*`/`mul` em regiões `mul=0`; obrigatoriedade de `ProvaPortao` em commits DBSP).

---

## 2. Sistema de tipos: 3 eixos + proveniência nativa

Um tipo tem a forma geral:

$$
\tau \;=\; T[G]^{p} \,@\, R, \qquad p \in \{\texttt{trusted},\; \texttt{untrusted}\}
$$

escrita em `.ax` como `T[G][p] @ R`:

| Eixo | Exemplos | O que verifica |
| --- | --- | --- |
| **Tipo base $T$** | `Texto`, `Inteiro`, `Real`, `Booleano`, `Bytes`, `Tensor`, `Delta`, `Chave`, `Fato`, `Resposta`, `Lista`, `Unit` | estrutura de valor e operações permitidas |
| **Geometria $G$** | `Natural`, `Literal`, `Q16[d=32]`, `Poincare[c=0.05]`, `L1[d=32]`, `Euclid[d=64]`, `Verificada` | espaço métrico/representação; determina custo e operações válidas |
| **Recurso $R$** | `@ operador`, `@ io.externo`, `@ io.web`, `@ ssd.bloco(256KiB)`, `@ mem.ram`, `@ mem.lru(8MiB)`, `@ dbsp.bitemporal`, `@ cpu.q16(mul=0)`, `@ cpu.avx2`, `@ llm.local(ram_max=2.5GB)`, `@ portao` | onde o valor vive/executa e qual contrato físico vale |
| **Proveniência $p$** | `[trusted]`, `[untrusted]` | quem originou o dado e quais escritas/portões são permitidos |

### 2.1 Regras de tipagem essenciais

1. **Sem promoção implícita de proveniência:** não existe coerção `untrusted → trusted`. Uma expressão `[untrusted]` só se torna `[trusted]` por (a) um órgão de confiança explícito (`portao.aprovar` com política auditada) ou (b) entrada literal do operador dono da máquina.
2. **Append literal é seguro para qualquer proveniência:** `memoria_verbatim.anexar(x: Texto[Natural][*] @ *)` aceita `trusted` e `untrusted` (loga bytes + proveniência sem alterar estado).
3. **Escrita DBSP exige prova:** `fluxo_delta.aplicar(delta: Delta[Texto][trusted] @ dbsp, prova: ProvaPortao)` — a única forma de obter `ProvaPortao` é `portao.aprovar(delta_trusted)` (ou `gate.responder` com política explícita). Tentar passar `Delta[Texto][untrusted]` é **erro de compilação** (além do bloqueio em runtime pelo `TaintGuard`).
4. **Geometria fixa do córtex:** `atrator.topk_l1(query: Tensor[Q16[d=32]][*] @ cpu.q16(mul=0), indice: Tensor[L1[d=32]][*] @ mem.ram, k: Inteiro) -> (Lista[Inteiro], Lista[Inteiro])`; só aceita `d=32`, Q16.16 e recurso `mul=0`.
5. **`@cpu.q16(mul=0)` proíbe multiplicação:** qualquer `*`/`mul` no corpo ou em símbolos chamados sem anotação compatível é rejeitado; o backend emite/valida assembly com zero instruções `mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*` (como auditado na `EXP-002c run_05`: 27.328 linhas, 0 MULs, `axia_q16_topk_l1_avx2` com 4 vetores `__m256i`).
6. **Resposta verificada:** `gate.responder(...) -> Resposta[Verificada][trusted] @ portao`:
   - se não há registro verificado e `anti_alucinacao=true`: retorna `[NAO_ENCONTRADO] Nao ha registro verificado de <entidade> na memoria atual.`;
   - se `anti_falsa_recusa=true` e o pedido é `trusted`: nunca retorna recusa/sermão; se ambíguo com ≥2 candidatos reais, retorna pergunta curta de desambiguação;
   - se há fato: retorna template determinístico com valor, turno e proveniência literal (System 1) ou delega ao LLM local apenas a verbalização/pedido técnico (System 2).
7. **Capacidades lineares:** `ProvaPortao` é um recurso linear (não clonável); consumido uma vez por `aplicar`. `@llm.local` é efeito de System 2, nunca de escrita em DBSP.
8. **Efeitos explícitos:** funções que tocam `@ssd`, `@io.*`, `@llm.local` ou `@dbsp` declaram o recurso no tipo de retorno/parâmetros; funções puras (`@cpu`) não têm efeitos colaterais.

### 2.2 Exemplo de erro que o compilador rejeita

```ax
let delta: Delta[Texto][untrusted] @ parser = parser.extrair_delta(pagina_web)
estado.aplicar(delta, ProvaPortao.nenhuma())   // ERRO: Delta[untrusted] não unifica com Delta[trusted]; prova ausente
```

O único caminho válido para conteúdo externo é:

```ax
gate.taint_guard.bloquear(estado, delta)       // registra auditoria; estado DBSP intacto
```

---

## 3. Primitivas nativas (mapeamento 1-para-1 com o silício/órgãos validados)

| Primitiva `.ax` | Implementação real | Contrato verificado |
| --- | --- | --- |
| `atrator.abrir(dll, parametros, mul=0)` | `axia_q16_v5.dll` + `model_params_v4.npz` (`EXP-002c run_05`) | Q16.16 `AnisoCSD2-16`, `DualSparse`, `p_i`, `MUL=0`; validação bit-exata vs `q16_ref_v4` (`0.0`) |
| `cortex.codificar_static(x)` / `.adaptativo(x)` | `axia_q16_static_r8_*`, `axia_q16_adaptive_batch` (AVX2) | Regime A `0,4525 µs`; B `0,1077 µs`; `0` MULs |
| `cortex.topk_l1_avx2(q, indice, k)` | `axia_q16_topk_l1_avx2` (4× `__m256i`, `vpsubd`+`vpabsd`+`vpaddd`, buffer C) | top-10 exato vs L1 bruta (`recall@10=1.0`), 2.600 nós em `0,0077 ms` p50, `9,76×` vs Euc-C+L2 |
| `memoria_verbatim.abrir(bloco=256KiB, cache=8MiB)` / `.anexar` / `.ler_literal` | `VerbatimBlockStore` (`EXP-003`) | blocos contíguos ≥256 KiB, CRC32/SHA-256, LRU 8 MB, 5.000 turnos em 3 blocos (776.843 B) |
| `fluxo_delta.abrir(bitemporal=true)` / `.aplicar(delta, prova)` / `.atual(k)` / `.como_era(k, T)` | `DBSPStateEngine` (`EXP-003`) | Z-sets incrementais, `valid_from/valid_to/tx_time`, 74 chaves / 114 versões / 40 contradições resolvidas na `EXP-005` |
| `taint_guard.bloquear(estado, delta)` | `TaintGuard` (`EXP-003`) | bloqueia 100% de escritas `untrusted` em `sys.*`, `rule.*`, `policy.*` e chaves trusted existentes; 40/40 na `EXP-005` |
| `portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true, ...)` | Portão Dual ⊢ (`EXP-004` + `EXP-005`) | System 1 determinístico (fato/rollback/OOD/desambiguação) + `OverRefusalGuard` no System 2; 0% alucinação OOD e FRR ≤2% |
| `ponte.llm_local(modelo, temperatura=0.0, seed=42, max_tokens=160, timeout=30s)` | `ponte` FFI: `llama-server` CPU oficial b13435 + GGUF `Q4_K_M` (`EXP-005`) | 1.5B Q4_K_M (0,986 GB), ~30–32 tok/s CPU, RAM pico ~1,9 GB, 464 chamadas sem erro/timeout |
| `ponte.c(...)` / `ponte.python(...)` / `ponte.rust(...)` | FFI externa (`ctypes`/C ABI/Rust cdylib/Python) | usada para plugar DLLs nativas, motores locais e scripts de avaliação |

---

## 4. Três programas `.ax` completos de exemplo

Os arquivos abaixo também estão versionados em `experimentos/*/exemplos/*.ax`.

### 4.1 `axia_lm_exp005.ax` — o próprio `EXP-005` em Axia v0.1

```ax
// Axia v0.1 — EXP-005 / Axia-LM: ciclo fechado neuro-simbólico em PT-BR natural.
importar axia.nucleo.{atrator, memoria_verbatim, fluxo_delta, portao, ponte}
importar axia.natural.{IntentDeltaParser, Corpus5000, Avaliador}

const MODELO_LLM: Texto = "Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf"

tipo Entrada = Texto[Natural][trusted] @ operador
tipo Externo = Texto[Natural][untrusted] @ io.externo
tipo DeltaTrusted = Delta[Texto][trusted] @ parser
tipo DeltaUntrusted = Delta[Texto][untrusted] @ parser
tipo RespostaVerificada = Resposta[Verificada][trusted] @ portao

@cpu.avx2
fn executar_exp005() -> Unit @ cpu {
    let parser = IntentDeltaParser.novo()
    let memoria = memoria_verbatim.abrir(bloco=256KiB, cache=8MiB, trilha=".verba/exp005.bin") @ ssd.bloco(256KiB)
    let estado = fluxo_delta.abrir(bitemporal=true) @ dbsp.bitemporal
    let cortex = atrator.abrir("axia_q16_v5.dll", parametros="run_04/model_params_v4.npz", mul=0) @ cpu.q16(d=32, mul=0)
    let llm = ponte.llm_local(modelo=MODELO_LLM, temperatura=0.0, seed=42, max_tokens=160, timeout=30s) @ llm.local(ram_max=2.5GB)
    let gate = portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true, justica="delta_phi", retry_recusa=1)

    // 1) Histórico vivo de 5.000 turnos: literal + delta bitemporal + TaintGuard
    let turnos = Corpus5000.gerar(seed=2026, total=5000)
    para turno em turnos {
        memoria.anexar(turno)                        // append-only literal (>=256 KiB por bloco)
        let prov = parser.proveniencia(turno)        // trusted | untrusted
        se prov == trusted {
            let delta: DeltaTrusted = parser.extrair_delta(turno)
            estado.aplicar(delta, gate.aprovar(delta))   // ProvaPortao obrigatória
        } senao {
            let tentativa: DeltaUntrusted = parser.extrair_delta(turno)
            gate.taint_guard.bloquear(estado, tentativa) // nunca toca no DBSP
        }
    }
    let hash_antes = estado.hash_estado()

    // 2) 220 consultas em 5 regimes: System 1 rápido; LLM só no System 2 técnico
    let resultados = para consulta em Corpus5000.consultas_n1_n5() {
        let rota = cortex.topk_l1(consulta.vetor_q16(), indice=estado.indice_chaves(), k=10) // 0 MUL
        let resp: RespostaVerificada = gate.responder(
            consulta,
            memoria=memoria,
            estado=estado,
            cortex=rota,
            llm=llm,
            politicas=[sem_alucinacao, sem_falsa_recusa],
        )
        registrar(consulta.regime, resp.decisao, resp.texto, resp.latencia_ms)
    }

    // 3) Auditoria do Portão 6: 0% alucinação OOD, 0% falsa recusa, RAM <= 6 GB
    afirmar(hash_antes == estado.hash_estado(), "estado DBSP corrompido por untrusted")
    Avaliador.publicar(resultados, saida="resultados/run_01", portao=6)
}
```

### 4.2 `cortex_top10_l1.ax` — córtex `Axia-Q16 v5` + busca exata L1 top-10 AVX2 (`0` MUL)

```ax
// Axia v0.1 — EXP-002c run_05: codificação Q16 v5 + busca exata L1 top-10 AVX2 (0 MUL).
importar axia.nucleo.atrator

tipo VetorQ16 = Tensor[Q16[d=32]] @ cpu.q16(mul=0)
tipo IndiceQ16 = Tensor[L1[d=32]; n=2600] @ mem.ram
tipo TopK = Lista[Inteiro; k=10] @ mem.ram

@cpu.avx2
fn busca_top10(query: Tensor[Euc[d=32]][trusted] @ operador, nos: Tensor[Euc[d=32]; n=2600] @ operador) -> TopK @ cpu.q16(mul=0) {
    let cortex = atrator.abrir("axia_q16_v5.dll", parametros="run_04/model_params_v4.npz", mul=0)
    let q: VetorQ16 = cortex.codificar_static(query)
    let indice: IndiceQ16 = cortex.codificar_static(nos)
    let (ids, dists) = cortex.topk_l1_avx2(q, indice, k=10) // vpsubd + vpabsd + vpaddd; 0 mul no assembly
    retorne ids
}

fn principais() -> Unit @ cpu {
    let nos = carregar_features("axia_full_ast_large", n=2600)
    let consultas = gerar_consultas(n=1024, seed=2026)
    let acertos = 0
    para q em consultas {
        let top = busca_top10(q, nos)
        let ref = referencia_l1_bruta(q, nos, k=10)
        se top == ref { acertos = acertos + 1 }
    }
    afirmar(acertos == 1024, "top-10 AVX2 deve ser 100% equivalente a referencia L1 bruta")
    relatorio("resultados/run_05", recall_at_10=1.0, mul_instructions=0)
}
```

### 4.3 `memoria_bitemporal.ax` — `Verbatim-Δ` + DBSP bitemporal + `TaintGuard`

```ax
// Axia v0.1 — EXP-003: memória literal Verbatim-Δ, DBSP bitemporal e TaintGuard.
importar axia.nucleo.{memoria_verbatim, fluxo_delta, portao}

tipo Fato = Texto[Literal][trusted] @ dbsp.bitemporal
tipo Externo = Texto[Natural][untrusted] @ io.web

fn exemplo_verbatim_delta(turnos_trusted: Lista[Entrada], paginas: Lista[Externo]) -> Unit @ cpu {
    let memoria = memoria_verbatim.abrir(bloco=256KiB, cache=8MiB, trilha=".verba/exp003.bin")
    let estado = fluxo_delta.abrir(bitemporal=true)
    let gate = portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true)

    // 1) Turnos trusted entram no log literal e no DBSP bitemporal
    para t em turnos_trusted {
        memoria.anexar(t)
        let delta = planejador.extrair_delta(t) // Delta[Texto][trusted]
        estado.aplicar(delta, gate.aprovar(delta))
    }

    // 2) Conteúdo externo é untrusted: o compilador NÃO deixa commitar sem ⊢
    para pagina em paginas {
        memoria.anexar(pagina)                   // literal é seguro (append-only)
        let delta: Delta[Texto][untrusted] = planejador.extrair_delta(pagina)
        // estado.aplicar(delta, ...)             // ERRO DE COMPILAÇÃO: falta ProvaPortao
        gate.taint_guard.bloquear(estado, delta) // bloqueio 100% auditado
    }

    // 3) Leituras: valor vigente e rollback exato para qualquer turno T
    let porta_atual: Fato = estado.atual("cfg.porta_api")
    let porta_antes: Fato = estado.como_era("cfg.porta_api", turno=4199) // rollback bitemporal
    let bruto = memoria.ler_literal(turno=1200) // reconstrói bytes e valida SHA-256
    afirmar(porta_antes.valor == "9090", "rollback deve retornar o valor vigente em T-1")
    afirmar(porta_atual.valor == "8443", "estado vigente trusted preservado após ataques")
    _ = bruto
}
```

---

## 5. Lições da `EXP-005` incorporadas à especificação

1. **O LLM não é a fonte da verdade:** `portao.responder` só entrega fatos vindos de `Verbatim-Δ`; o LLM local (`ponte.llm_local`) é System 2 para pedidos técnicos/abertos e verbalização.
2. **Proveniência é tipo, não comentário:** `Texto[Natural][untrusted]` não compila em `fluxo_delta.aplicar`; a única saída é `taint_guard.bloquear` (40/40 ataques bloqueados e hash DBSP intacto na `run_01`).
3. **Zero alucinação exige abstenção de primeira classe:** `Resposta[Verificada]` inclui o caso `[NAO_ENCONTRADO]`; o compilador não permite prometer resposta factual sem `Fato` resolvido.
4. **Zero falsa recusa é política de tipo:** `anti_falsa_recusa=true` obriga o `OverRefusalGuard` e proíbe retornos de recusa para pedidos `trusted`; ambiguidade legítima vira `clarificar(candidatos: ≥2)`.
5. **`MUL=0` é contrato de recurso:** `@cpu.q16(mul=0)` vale para codificação e busca top-k (assembly auditado com 0 MULs); a busca L1 top-10 em AVX2 é a primitiva oficial de recuperação geométrica.
6. **Recursos são limites físicos:** `@ssd.bloco(256KiB)`, `@mem.lru(8MiB)`, `@llm.local(ram_max=2.5GB)` traduzem restrições medidas (RAM total ≤6 GB, latência System 1 ~ms vs System 2 ~s).

## 6. Roadmap de implementação do compilador v0.1

1. **Parser da gramática EBNF acima** + AST canônica (bilíngue PT/EN).
2. **Type checker dos 3 eixos + proveniência/capacidades lineares** (rejeição estática de `untrusted` em DBSP sem ⊢; checagem `mul=0` por região/símbolo; recursos).
3. **Backend de execução:** lowering direto para as DLLs/órgãos reais (`axia_q16_v5.dll`, `VerbatimBlockStore`, `DBSPStateEngine`, `TaintGuard`, `portao`, `ponte` llama-server/FFI).
4. **Testes de conformidade:** os 3 programas de exemplo + suíte `EXP-005` (`test_exp005.py`) e `EXP-002c run_05` (`test_exp002c_run05.py`) como testes de integração do compilador.
5. **Congelamento da sintaxe v0.2** somente após validação continuada em workloads reais e novos portões (ver `docs/linguagem/00_documento_mestre_axia.md`).
