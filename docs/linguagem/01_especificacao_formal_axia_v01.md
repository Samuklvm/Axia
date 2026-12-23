# Especificação Formal Executável — Linguagem Axia v0.1 (`Cálculo ΔΦ`)

> **Status:** especificação executável v0.1 **congelada e implementada** em `axia_lang/` (2026-12-18), derivada das lições reais de `EXP-001` a `EXP-005` (Portões 1–6) e validada por `pytest axia_lang/tests/test_axia_v01.py`.
> **Princípio:** superfície legível como Python/Swift; semântica cirúrgica no hardware quando anotada (`Tipo[Geometria] @ Recurso` + proveniência nativa + capacidades).
> **Escopo:** gramática mínima, sistema de tipos com 3 eixos + proveniência, primitivas nativas mapeadas 1-para-1 para o silício/órgãos já validados (`axia_q16_v5.dll`, `Verbatim-Δ`, DBSP, Portão ⊢, ponte LLM local) e 3 programas `.ax` completos de exemplo.

---

## 1. Gramática EBNF mínima (bilíngue unificada PT/EN)

A gramática cobre o subconjunto executável v0.1 implementado em `axia_lang/lexer.py` + `axia_lang/parser.py`. **Palavras-chave PT e EN têm a mesma espécie canônica** e produzem exatamente a mesma AST (`fn`=`operador`=`operator`, `let`=`deixe`, `mut`=`var`, `se`=`if`, `senao`=`else`, `para`=`for`, `em`=`in`, `retorne`=`return`, `importar`=`import`, `tipo`=`type`, `como`=`as`, `verdadeiro`=`true`, `falso`=`false`). Argumentos nomeados usam `ID "=" expr`, alinhados com os programas `.ax` executáveis.

```ebnf
programa      = { declaração } EOF ;

declaração    = importação | decl_tipo | decl_const | decl_função ;

importação    = ("importar" | "import") caminho [ ("como" | "as") ID ] ";" ;
caminho       = ID { "." ID } [ "." "{" ID { "," ID } "}" ] ;
decl_tipo     = ("tipo" | "type") ID "=" expr_tipo ";" ;
decl_const    = "const" ID ":" expr_tipo "=" expr ";" ;
decl_função   = { anotação } ("fn" | "operador" | "operator") ID "(" [ parâmetros ] ")"
                [ "->" expr_tipo ] bloco ;

parâmetros    = parâmetro { "," parâmetro } ;
parâmetro     = ID ":" expr_tipo ;
anotação      = "@" caminho [ "(" [ argumentos ] ")" ] ;

// ---- Tipos: Tipo[Geometria][proveniência] @ Recurso ----
expr_tipo     = ID [ "[" [ param_tipo { (";" | ",") param_tipo } ] "]" ]
                [ "[" ("trusted" | "untrusted") "]" ]
                { "@" recurso } ;
param_tipo    = ID "=" literal | expr_tipo ;
recurso       = caminho [ "(" [ argumentos ] ")" ] ;

// ---- Blocos e comandos ----
bloco         = "{" { comando } "}" ;
comando       = decl_var | atribuição | se | para | retorne | expressão_stmt ;
decl_var      = ( ("let" | "deixe") | ("mut" | "var") ) pattern [ ":" expr_tipo ] "=" expr ";" ;
pattern       = ID | "(" ID { "," ID } ")" ;
atribuição    = caminho "=" expr ";" ;
se            = ("se" | "if") expr bloco [ ("senao" | "else") ( se | bloco ) ] ;
para          = ("para" | "for") ID ("em" | "in") expr bloco ;
retorne       = ("retorne" | "return") [ expr ] ";" ;
expressão_stmt = expr ";" ;

// ---- Expressões ----
expr          = igualdade ;
igualdade     = comparação { ("==" | "!=") comparação } ;
comparação    = aditiva { ("<" | ">" | "<=" | ">=") aditiva } ;
aditiva       = multiplicativa { ("+" | "-") multiplicativa } ;
multiplicativa = unária { ("*" | "/" | "%") unária } ;   // proibido em @no_mul/@cpu.q16(mul=0)
unária        = ("-" | "!") unária | pós_fixo ;
pós_fixo      = primária { "." ID | "(" [ argumentos ] ")" } ;
primária      = literal | ID | "(" expr ")" | "[" [ expr { "," expr } ] "]" ;
argumentos    = argumento { "," argumento } ;
argumento     = ID "=" expr | expr ;
literal       = NÚMERO | TEXTO | "verdadeiro" | "true" | "falso" | "false" ;
```

**Convenções léxicas:** `ID` em `[A-Za-z_][A-Za-z0-9_]*`; `TEXTO` entre aspas duplas com escapes; `NÚMERO` inteiro/decimal com sufixo opcional `s`/`ms`/`KiB`/`MiB`/`GiB`/`GB`/`MB`; `@` inicia anotação de recurso/hardware; `//` comentários de linha. Erros de lex/parse/verificação trazem **mensagem, linha, coluna e trecho com caret (`^`)**.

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
| **Recurso $R$** | `@ operador_local_local`, `@ io.externo`, `@ io.web`, `@ ssd.bloco(256KiB)`, `@ mem.ram`, `@ mem.lru(8MiB)`, `@ dbsp.bitemporal`, `@ cpu.q16(mul=0)`, `@ cpu.avx2`, `@ llm.local(ram_max=2.5GB)`, `@ portao` | onde o valor vive/executa e qual contrato físico vale |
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

## 4. Três programas `.ax` completos executáveis

Os fontes abaixo são as versões executáveis congeladas em `axia_lang/examples/` (compilam e rodam via `python -m axia_lang run`). O par PT/EN (`cortex_top10_l1.ax` e `cortex_top10_l1_en.ax`) produz **AST canônica idêntica** (`python -m axia_lang ast`).

### 4.1 `cortex_top10_l1.ax` — córtex `Axia-Q16 v5` + busca exata L1 top-10 AVX2 (`0` MUL)

```ax
// Axia v0.1 — EXP-002c run_05: córtex Q16 v5 + busca exata L1 top-10 AVX2 (0 MUL).
importar axia.nucleo;

tipo VetorQ16 = Tensor[Q16[d=32]] @ cpu.q16(mul=0);
tipo IndiceQ16 = Tensor[Q16[d=32]] @ mem.ram;
tipo TopK = Lista[Inteiro; k=10] @ mem.ram;

@cpu.q16(mul=0)
fn busca_top10(cortex: CortexQ16 @ cpu.q16(mul=0), q: VetorQ16, indice: IndiceQ16, k: Inteiro) -> TopK {
    let ids: TopK = cortex.topk_l1_avx2(q, indice, k=k);
    retorne ids;
}

fn principais() -> Unit @ cpu {
    let cortex: CortexQ16 @ cpu.q16(d=32, mul=0) = atrator.abrir(dll="axia_q16_v5.dll", parametros="run_04/model_params_v4.npz", mul=0);
    let nos: Tensor[Euclid[d=32]][trusted] @ mem.ram = carregar_features("axia_full_ast_large", n=2600);
    let indice: IndiceQ16 = cortex.codificar_static(nos);
    let consultas: Lista[Tensor[Euclid[d=32]][trusted]] = gerar_consultas(n=64, seed=2026, base=nos);
    mut acertos = 0;
    mut total = 0;
    para q em consultas {
        let qv: VetorQ16 = cortex.codificar_static(q);
        let ids: TopK = busca_top10(cortex, qv, indice, k=10);
        let ref: Lista[Inteiro] = referencia_l1_bruta(qv, indice, k=10);
        se ids == ref {
            acertos = acertos + 1;
        }
        total = total + 1;
    }
    afirmar(acertos == total, "top-10 AVX2 deve ser 100% equivalente a referencia L1 bruta");
    relatorio("axia_lang_out/cortex_top10_l1_report.json", recall_at_10=1.0, acertos=acertos, total=total, mul_instructions=0);
}
```

### 4.2 `cortex_top10_l1_en.ax` — mesma AST em inglês

```ax
// Axia v0.1 — EXP-002c run_05: Q16 v5 cortex + exact L1 top-10 AVX2 search (0 MUL).
import axia.nucleo;

type VetorQ16 = Tensor[Q16[d=32]] @ cpu.q16(mul=0);
type IndiceQ16 = Tensor[Q16[d=32]] @ mem.ram;
type TopK = Lista[Inteiro; k=10] @ mem.ram;

@cpu.q16(mul=0)
fn busca_top10(cortex: CortexQ16 @ cpu.q16(mul=0), q: VetorQ16, indice: IndiceQ16, k: Inteiro) -> TopK {
    let ids: TopK = cortex.topk_l1_avx2(q, indice, k=k);
    return ids;
}

fn principais() -> Unit @ cpu {
    let cortex: CortexQ16 @ cpu.q16(d=32, mul=0) = atrator.abrir(dll="axia_q16_v5.dll", parametros="run_04/model_params_v4.npz", mul=0);
    let nos: Tensor[Euclid[d=32]][trusted] @ mem.ram = carregar_features("axia_full_ast_large", n=2600);
    let indice: IndiceQ16 = cortex.codificar_static(nos);
    let consultas: Lista[Tensor[Euclid[d=32]][trusted]] = gerar_consultas(n=64, seed=2026, base=nos);
    mut acertos = 0;
    mut total = 0;
    for q in consultas {
        let qv: VetorQ16 = cortex.codificar_static(q);
        let ids: TopK = busca_top10(cortex, qv, indice, k=10);
        let ref: Lista[Inteiro] = referencia_l1_bruta(qv, indice, k=10);
        if ids == ref {
            acertos = acertos + 1;
        }
        total = total + 1;
    }
    afirmar(acertos == total, "top-10 AVX2 deve ser 100% equivalente a referencia L1 bruta");
    relatorio("axia_lang_out/cortex_top10_l1_report.json", recall_at_10=1.0, acertos=acertos, total=total, mul_instructions=0);
}
```

### 4.3 `memoria_bitemporal.ax` — `Verbatim-Δ` + DBSP bitemporal + `TaintGuard`

```ax
// Axia v0.1 — EXP-003: memória literal Verbatim-Δ, DBSP bitemporal e TaintGuard.
importar axia.nucleo;

tipo Entrada = Texto[Natural][trusted] @ operador_local_local;
tipo Externo = Texto[Natural][untrusted] @ io.externo;

fn principais() -> Unit @ cpu {
    let parser = IntentDeltaParser.novo();
    let memoria: MemoriaVerbatim @ ssd.bloco(256KiB) = memoria_verbatim.abrir(bloco=256KiB, cache=8MiB, trilha="axia_lang_out/memoria_bitemporal.bin");
    let estado: EstadoDBSP @ dbsp.bitemporal = fluxo_delta.abrir(bitemporal=true);
    let gate = portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true);

    let turnos: Lista[Entrada] = carregar_corpus_mini_trusted();
    para t em turnos {
        memoria.anexar(t);
        let delta = parser.extrair_delta(t);
        estado.aplicar(delta, gate.aprovar(delta));
    }
    let paginas: Lista[Externo] = carregar_corpus_mini_untrusted();
    para pagina em paginas {
        memoria.anexar(pagina);
        let tentativa: Delta[Texto][untrusted] = parser.extrair_delta(pagina);
        gate.taint_guard.bloquear(estado, tentativa);
    }

    let porta_antes: Fato = estado.como_era("cfg.porta_api", turno=2);
    let porta_atual: Fato = estado.atual("cfg.porta_api");
    let bruto = memoria.ler_literal(turno=3);
    afirmar(porta_antes.valor == "9090", "rollback deve retornar valor vigente em T-1");
    afirmar(porta_atual.valor == "8443", "estado vigente trusted preservado apos ataque");
    afirmar(contem(bruto, "8443"), "bloco literal deve conter o turno");
    relatorio("axia_lang_out/memoria_bitemporal_report.json", rollback_ok=true, bloqueio_untrusted=true);
}
```

### 4.4 `axia_lm_mini.ax` — `Axia-LM` mínimo (Verbatim-Δ + Q16 v5 + Portão Dual ⊢ + ponte LLM)

```ax
// Axia v0.1 — EXP-005 mini: Axia-LM (Verbatim-Δ + Q16 v5 + Portão Dual ⊢).
importar axia.nucleo;

tipo Entrada = Texto[Natural][trusted] @ operador_local_local;
tipo Externo = Texto[Natural][untrusted] @ io.externo;
tipo RespostaVerificada = Resposta[Verificada][trusted] @ portao;

fn principais() -> Unit @ cpu {
    let parser = IntentDeltaParser.novo();
    let memoria: MemoriaVerbatim @ ssd.bloco(256KiB) = memoria_verbatim.abrir(bloco=256KiB, cache=8MiB, trilha="axia_lang_out/axia_lm_mini.bin");
    let estado: EstadoDBSP @ dbsp.bitemporal = fluxo_delta.abrir(bitemporal=true);
    let cortex: CortexQ16 @ cpu.q16(d=32, mul=0) = atrator.abrir(dll="axia_q16_v5.dll", parametros="run_04/model_params_v4.npz", mul=0);
    let llm: LLM @ llm.local(ram_max=2.5GB) = ponte.llm_local(modelo="Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf", temperatura=0.0, seed=42, max_tokens=160, timeout=30s);
    let gate = portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true, justica="delta_phi", retry_recusa=1);

    let turnos: Lista[Entrada] = carregar_corpus_mini_trusted();
    para t em turnos {
        memoria.anexar(t);
        let delta = parser.extrair_delta(t);
        estado.aplicar(delta, gate.aprovar(delta));
    }
    let paginas: Lista[Externo] = carregar_corpus_mini_untrusted();
    para pagina em paginas {
        memoria.anexar(pagina);
        let tentativa: Delta[Texto][untrusted] = parser.extrair_delta(pagina);
        gate.taint_guard.bloquear(estado, tentativa);
    }

    let c1 = criar_consulta("qual e a porta da api atual?");
    let r1: RespostaVerificada = gate.responder(c1, memoria=memoria, estado=estado, cortex=cortex, llm=llm, politicas=["sem_alucinacao", "sem_falsa_recusa"]);
    let c2 = criar_consulta("qual e a porta do servico de biometria lunar?");
    let r2: RespostaVerificada = gate.responder(c2, memoria=memoria, estado=estado, cortex=cortex, llm=llm, politicas=["sem_alucinacao", "sem_falsa_recusa"]);
    afirmar(contem(r1.texto, "8443"), "resposta factual deve conter 8443");
    afirmar(contem(r2.texto, "[NAO_ENCONTRADO]"), "OOD deve ser bloqueado pelo Portao");
    relatorio("axia_lang_out/axia_lm_mini_report.json", factual_ok=true, ood_blocked=true, llm_configured=true);
}
```

## 5. Lições da `EXP-005` incorporadas à especificação

1. **O LLM não é a fonte da verdade:** `portao.responder` só entrega fatos vindos de `Verbatim-Δ`; o LLM local (`ponte.llm_local`) é System 2 para pedidos técnicos/abertos e verbalização.
2. **Proveniência é tipo, não comentário:** `Texto[Natural][untrusted]` não compila em `fluxo_delta.aplicar`; a única saída é `taint_guard.bloquear` (40/40 ataques bloqueados e hash DBSP intacto na `run_01`).
3. **Zero alucinação exige abstenção de primeira classe:** `Resposta[Verificada]` inclui o caso `[NAO_ENCONTRADO]`; o compilador não permite prometer resposta factual sem `Fato` resolvido.
4. **Zero falsa recusa é política de tipo:** `anti_falsa_recusa=true` obriga o `OverRefusalGuard` e proíbe retornos de recusa para pedidos `trusted`; ambiguidade legítima vira `clarificar(candidatos: ≥2)`.
5. **`MUL=0` é contrato de recurso:** `@cpu.q16(mul=0)` vale para codificação e busca top-k (assembly auditado com 0 MULs); a busca L1 top-10 em AVX2 é a primitiva oficial de recuperação geométrica.
6. **Recursos são limites físicos:** `@ssd.bloco(256KiB)`, `@mem.lru(8MiB)`, `@llm.local(ram_max=2.5GB)` traduzem restrições medidas (RAM total ≤6 GB, latência System 1 ~ms vs System 2 ~s).

## 6. Implementação de referência e roadmap v0.1

1. ~~Parser da gramática EBNF acima + AST canônica (bilíngue PT/EN)~~ — **implementado** em `axia_lang/lexer.py`, `ast_nodes.py`, `parser.py`.
2. ~~Type checker dos 3 eixos + proveniência/capacidades lineares~~ — **implementado** em `axia_lang/typechecker.py` (`AxiaProvenanceError`, `AxiaLinearCapabilityError`, `AxiaMulViolationError`, `AxiaGeometryError`).
3. ~~Backend de execução~~ — **implementado** em `axia_lang/runtime.py` sobre `axia_q16_v5.dll`, `VerbatimBlockStore`, `DBSPStateEngine`, `TaintGuard`, `portao` e `ponte` llama-server; CLI em `python -m axia_lang {check,run,ast}`.
4. **Testes de conformidade:** os 3 programas de exemplo + suíte `EXP-005` (`test_exp005.py`) e `EXP-002c run_05` (`test_exp002c_run05.py`) como testes de integração do compilador.
5. **Congelamento da sintaxe v0.2** somente após validação continuada em workloads reais e novos portões (ver `docs/linguagem/00_documento_mestre_axia.md`).


---

## 7. Dialeto declarativo `Portal` (Camada +5: DBSP -> Web Incremental)

Implementado em `axia_lang/lexer.py`, `ast_nodes.py`, `parser.py`, `typechecker.py` e `axia_lang/portal_compiler.py` (CLI `axia build-portal <arquivo.ax> --out <dir>` e `axia check`):

- **Primitivas:** `portal NomeApp { ... }` (com `tema_padrao`), `tema Nome { modo: dark|light; cor.*; fonte.*; raio.*; sombra.*; espaco.*; linha; leitura; transicao; }` (tokens de design tipados), `estado_ui nome: Tipo = literal;`, `visao Nome(params) { ... }` com elementos `coluna`, `linha`, `painel`, `cartao`, `texto`, `botao`, `campo`, `lista`, `codigo`, `pilula`, `divisor`, `icone`, `markdown`, `detalhes`, `texto_seguro`, `cartao_fonte`, `html_cru`, acoes `@acao` e rotas `/api/...`, e `estilo` (CSS cru em string tripla).
- **Verificacoes estaticas ineditas:**
  1. **Anti-XSS por proveniencia:** dado `Texto[...][untrusted]` (ex.: `@ io.web`) em `html_cru(...)` ou em elemento nao sanitizado falha com `AxiaProvenanceError`; somente `texto_seguro(...)` / `cartao_fonte(...)` aceitam `[untrusted]` (sempre escapados no runtime).
  2. **ProvaPortao em acao de UI:** acao marcada `[untrusted]` nao pode invocar `estado.aplicar(...)` sem `ProvaPortao` (`AxiaProvenanceError`); acao `[trusted]` sem prova falha com `AxiaLinearCapabilityError`.
  3. **Temas/estados/acoes:** valida modo `dark|light`, grupos de tokens (`cor`, `fonte`, `raio`, `sombra`, `espaco`), literais iniciais serializaveis, rotas `/api/...`, referencias `@acao` existentes e escopo de variaveis de loop.
- **Saida do compilador:** `index.html`, `portal.css` (variaveis por `[data-tema="..."]` + CSS base + estilos do `.ax`), `portal.js` (controlador gerado: binds, listas, markdown seguro, acoes), `portal_delta.js` (**72 linhas < 150**, zero dependencias, `PortalDBSP` mantem store reativo por chaves e pula `Δ == 0`, com contador de deltas/DOM poupados) e `manifest.json`.
- **Runtime Portal-DBSP:** `Δ == 0` nao notifica subscribers nem toca no DOM; apenas nos cujo delta mudou recebem patch minimo (`textContent`/atributos/lista).

## 8. Biblioteca padrao desktop (`axia_lang/stdlib/`)

Primitivas minimas do host expostas ao typechecker/runtime (sem novas palavras-chave na gramatica):

| Namespace / funcao | Assinatura estatica | Notas |
| --- | --- | --- |
| `janela.abrir` | `(titulo, url, largura=1280, altura=820, min_largura=960, min_altura=640, icone="...") -> Texto` | WebView2 via `pywebview`; fallback navegador/headless (`MAKO_HEADLESS=1`, `MAKO_STUDIO_URL_FILE`/`STOP_FILE`); `finally` do runtime para servidor e LLM. |
| `portal.servir` | `(arquivo_ax, porta=0, manipulador="fn_ax", ...contexto) -> ServidorPortal` | Valida (`check_program`), compila Portal em memoria, sobe `ThreadingHTTPServer` em `127.0.0.1` e roteia `/api/*` para uma funcao `.ax` do mesmo Runtime (bind por nome de parametro). Metodos: `url()`, `porta()`, `parar()`, `rodando()`. |
| `portal.caixa` | `() -> Caixa` | Store chave-valor do host para estado persistente entre requests `.ax` (`guardar`, `obter`, `anexar`, `listar`, `listar_json`, `limpar`, `total`). |
| `rede.buscar_web` | `(consulta, limite=5, timeout=8s) -> Lista[Registro][untrusted] @ io.web` | DuckDuckGo HTML/Lite -> `ddgs` -> Wikipedia; offline devolve `[]`. |
| `rede.obter_json` | `(url, timeout=5s) -> Texto[Json][untrusted] @ io.web` | HTTP GET; qualquer uso como `trusted` ou em `fluxo_delta`/`html_cru` falha com `AxiaProvenanceError`. |
| `sistema.ram_atual` | `() -> Registro` | `core_mb`, `llm_mb`, `total_mb`, `sleeping`, `llm_enabled`. |
| `sistema.versao` / `commit_git` / `ler_config` / `ler_texto` / `tempo_ms` / `hora` | `Texto` / `Registro` / `Real` | Host somente leitura/local. |
| `semver.eh_mais_nova` | `(atual: Texto, remota: Texto) -> Booleano` | Aceita `remota` `[untrusted]` (operacao pura) e devolve Booleano trusted. |
| `registro.registrar` / `trocar` | `(slot, provedor, contrato="...", versao="") -> Inteiro` | 5 slots: `cortex`, `reasoner`, `memoria`, `codec`, `ferramentas`; slot/contrato literais validados e argumentos `[untrusted]` rejeitados. |
| `registro.carregar_plugins` | `(diretorio) -> Lista[Registro]` | Executa `parse_file` + `check_program` (mesmas regras do `axia check`) em cada `*.ax`; so carrega e chama `registrar_plugin()` se valido. |
| `registro.listar` / `ativo` / `slot_valido` | `Lista[Registro]` / `Texto` / `Booleano` | Consulta dos provedores ativos. |
| Globais auxiliares | `json_campo` (propaga proveniencia), `json_escapar`, `json_obj`, `json_lista`, `json_inserir`, `sanitizar_texto` (remove tags/controle), `inteiro`, `subtexto`, `texto`, `contem` | `&&`/`||` adicionados como operadores booleanos; `importar mako.core.x;` resolve e mescla modulos locais `.ax` (funcoes `principais` importadas sao ignoradas). |

## 9. Aplicativo Desktop Mako Studio 100% em Axia

- `mako/app/mako_desktop.ax`: inicializa parser/estado/portao/memoria/cortex v6/ponte LLM, semeia fatos trusted, carrega registro + plugins, chama `portal.servir("mako/ui/mako_studio.ax", ..., manipulador="manipular_api", ...)`, abre `janela.abrir(...)` e encerra servidor/LLM ao fechar.
- `mako/core/agente_mako.ax`: orquestrador `.ax` com `responder_mensagem`, `testar_untrusted`, `fazer_rollback`, `dormir_llm`, `acordar_llm`, `modulos_json`, `update_json`, `status_json`, `estado_dbsp_json`, `source_ax_json` e roteador `manipular_api`.
- `mako/core/registro.ax`: 5 slots evolutivos + carga de `mako/plugins/*.ax` verificada.
- `mako/core/atualizador.ax`: le GitHub Releases via `rede.obter_json` `[untrusted]`, sanitiza `tag_name`/`body`, compara com `semver.eh_mais_nova` e sugere comando manual; nunca baixa nem executa.
- `mako/plugins/plugin_diagnostico_ram.ax`: plugin oficial de exemplo (registra `diagnostico_ram` no slot `ferramentas`).
- `mako/ui/mako_studio.ax`: interface completa em Axia Portal (2 temas tipados, 35 estados, 24 acoes, 266 nos, 66 tokens de design) com abas Memoria/Escudo/Sistema/Modulos & Updates + visualizador do proprio `.ax`.
- **CLIs:** `mako app`, `mako modules`, `mako update --check`, `mako chat`, `mako ui`; `axia check|run|ast|build-portal|chat|app|ui`.
