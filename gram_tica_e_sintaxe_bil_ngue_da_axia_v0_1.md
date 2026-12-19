# Especificação de Gramática e Sintaxe — Axia v0.1 (`.ax`)

- **Versão:** `0.1-draft`
- **Paradigma:** Fluxo Variacional ($\Delta\Phi$), Complexidade Progressiva e Bilinguismo Canônico (`PT` $\leftrightarrow$ `EN`)
- **Regra de Projeção Léxica:** O compilador opera exclusivamente sobre IDs semânticos da AST Canônica. Um arquivo pode ser escrito em `#idioma(pt)` ou `#lang(en)` (ou projetado automaticamente pelo LSP no editor) gerando **exatamente o mesmo binário e o mesmo hash de AST** com custo `0%` em tempo de execução.

---

## 1. Tabela de Bijeção Léxica (`PT` $\leftrightarrow$ `EN`)

| ID Canônico da AST | Português (`#idioma(pt)`) | Inglês (`#lang(en)`) | Papel Semântico |
| :--- | :--- | :--- | :--- |
| `KW_FN` | `funcao` | `fn` | Declaração de função / lente |
| `KW_STATE` | `estado` | `state` | Estado persistente / incremental |
| `KW_FLOW` | `fluxo` | `flow` | Fluxo reativo de deltas ($\partial_\Delta$) |
| `KW_AGENT` | `agente` | `agent` | Unidade cognitiva/autônoma isolada |
| `KW_SCREEN` | `tela` | `screen` | Interface declarativa (WebGPU / Nativo) |
| `KW_IMPORT` | `importar` | `import` | Importação de módulo ou ponte FFI (`c::`, `py::`, `rs::`) |
| `KW_IF` / `KW_ELSE` | `se` / `senao` | `if` / `else` | Ramificação condicional |
| `KW_VERIFY` | `verificar` | `verify` | Contrato formal / portão de verificação ($\vdash$) |
| `KW_CONVERGE` | `convergir` | `converge` | Laço de atrator até ponto fixo ($\rightsquigarrow_\varepsilon$) |
| `KW_INTERVENE` | `intervir` | `intervene` | Operador causal $\operatorname{do}(X = x)$ |
| `TY_UNIQUE` | `Unico<T>` | `Unique<T>` | Tipo linear (posse exclusiva, zero-copy) |
| `TY_SECRET` | `Segredo<T>` | `Secret<T>` | Tipo IFC de sigilo (não vaza para rede/memória) |
| `TY_UNTRUSTED` | `NaoConfiavel<T>` | `Untrusted<T>` | Tipo IFC de entrada externa (bloqueia *prompt injection*) |
| `ATTR_SURGICAL` | `@cirurgico` | `@surgical` | Regime contrativo ($\hat{\lambda} < 0$), zero invenção |
| `ATTR_CREATIVE` | `@criativo` | `@creative` | Regime exploratório ($\hat{\lambda} \approx 0$) em *sandbox* |
| `ATTR_BUDGET` | `@orcamento` | `@budget` | Prova estática de teto de tempo, RAM e banda |
| `ATTR_LAYOUT` | `@layout(SoA)` | `@layout(SoA)` | Arranjo físico contíguo em memória para SIMD/cache |
| `ATTR_REVERSIBLE` | `@reversivel` | `@reversible` | Estado com histórico exato e *rollback* por delta |
| `ATTR_GPU` | `@gpu` | `@gpu` | Compila bloco diretamente para shader (Vulkan/WebGPU) |

---

## 2. Gramática Formal EBNF (Núcleo v0.1)

```ebnf
Programa       ::= DiretivaIdioma? Declaracao* ;
DiretivaIdioma ::= ("#idioma" | "#lang") "(" ("pt" | "en") ")" ;

Declaracao     ::= Importacao
                 | DeclEstado
                 | DeclFuncao
                 | DeclAgente
                 | DeclTela ;

Importacao     ::= ("importar" | "import") EscopoFFI? CaminhoModulo ;
EscopoFFI      ::= ("c" | "rs" | "py" | "js" | "ax") "::" ;

Atributo       ::= "@" Ident ( "(" ListaArgs? ")" )? ;

DeclFuncao     ::= Atributo* ("funcao" | "fn") Ident "(" Params? ")" ("->" Tipo)? Bloco ;
DeclEstado     ::= Atributo* ("estado" | "state") Ident ":" Tipo ("=" Expr)? ;
DeclAgente     ::= Atributo* ("agente" | "agent") Ident "{" MembroAgente* "}" ;
DeclTela       ::= Atributo* ("tela" | "screen") Ident "(" Params? ")" "{" NoUI* "}" ;

Tipo           ::= IdentGenerico ( "[" Algebra "]" )? ( "@" LocalFisico )? ;
Algebra        ::= "T3" | "H^n" | "G301" | "Exato" | "Exact" ;
LocalFisico    ::= "reg" | "ram" | "vram" | "nvme" ;

Stmt           ::= DeclFluxo
                 | Verificar
                 | Convergir
                 | Intervir
                 | SeSenao
                 | Expr ;

DeclFluxo      ::= ("fluxo" | "flow") Ident "=" Expr ;
Verificar      ::= ("verificar" | "verify") Expr ( ("senao" | "else") Bloco )? ;
Convergir      ::= ("convergir" | "converge") Ident ("sob" | "under") Expr
                   ("ate" | "until") Expr Bloco? ;
Intervir       ::= ("intervir" | "intervene") "(" Ident "=" Expr ")" Bloco ;
```

---

## 3. Exemplos Práticos em Axia (`.ax`)

### Exemplo A: Bilinguismo 1-para-1 (Mesma AST, Mesmo Binário)

```text
// === Versão em Português ===
#idioma(pt)

@cirurgico @orcamento(tempo: 2ms, ram: 64KB)
funcao transferir(
    origem: Unico<Conta>,
    valor: Moeda,
    senha: Segredo<Texto>,
    permissao: CapacidadeBanco
) -> Resultado<Recibo, Erro> {
    verificar permissao.autenticar(senha) senao { retornar Erro.Negado }
    verificar origem.saldo >= valor senao { retornar Erro.SaldoInsuficiente }
    retornar origem.debitar(valor)
}
```

```text
// === Mesma AST em Inglês ===
#lang(en)

@surgical @budget(time: 2ms, ram: 64KB)
fn transfer(
    source: Unique<Account>,
    amount: Currency,
    password: Secret<Text>,
    cap: BankCapability
) -> Result<Receipt, Error> {
    verify cap.authenticate(password) else { return Error.Denied }
    verify source.balance >= amount else { return Error.InsufficientFunds }
    return source.debit(amount)
}
```

### Exemplo B: Agente Autônomo do *Nexo Village* (`MUL = 0`, 3D Clifford, Zero-Delta)

```text
#idioma(pt)
importar rs::vulkan_bridge

@layout(SoA) @reversivel
estado aldeoes: Tabela<Aldeao>

agente Ferreiro @orcamento(tempo: 500us, ram: 16KB) {
    // Memória episódica reversível (0% perda) + núcleo ternário hiperbólico (MUL=0)
    estado memoria: GrafoBitemporal @nvme
    estado cerebro: AtratorBanach<32>[T3, H^n] @ram
    estado pose: Motor3D[G301] // Posição + rotação 3D unificadas (Álgebra de Clifford)

    // Só acorda quando um delta real entra no campo de percepção (Δ = 0 -> 0 ciclos)
    fluxo evento = mundo.perceber_deltas(raio: 15m)

    reagir(evento) {
        // Raciocínio em laço com parada adaptativa por Δ e portão anti-alucinação
        convergir decisao sob cerebro.avaliar(evento, memoria) ate delta < 0.05 {
            se decisao.incerto {
                // Abstenção epistêmica: consulta fato exato antes de agir
                fatos = memoria.buscar_exato(evento.ator)
                decisao = cerebro.reavaliar(evento, fatos) @cirurgico
            }
        }

        // Intervenção causal explícita no mundo (emitindo apenas 1 delta zero-copy)
        intervir(acao = decisao.melhor_oferta) {
            mundo.emitir(Unico(acao))
        }
    }
}
```

### Exemplo C: Web Ultra-Leve (WASM + WebGPU, Zero Virtual DOM) + Ponte Python

```text
#idioma(pt)
importar py::numpy // FFI nativa quando necessário

@alvo(web_gpu, nativo)
tela MapaNexoVillage(fluxo_mundo: Fluxo<aldeoes>) {
    // Diferenciação incremental: recalcula apenas os bytes que mudaram
    ativos = fluxo_mundo.contar(.acordado)

    camada_3d(fps: 120, iluminacao: fisica) @gpu {
        renderizar_instancias(fluxo_mundo.poses_SoA)
    }

    painel(canto: superior_direito, fundo: vidro(0.18)) {
        texto("Agentes ativos: {ativos}")
    }
}
```

---

## 4. Contrato da **Axia Mind** (Chat Integrado à Sintaxe)

Quando o desenvolvedor usa o chat da **Axia Mind** no editor, o fluxo é:
1. **Entrada em linguagem natural** (`PT` ou `EN`) $\to$ **Síntese guiada pela gramática EBNF acima** (decodificação restrita pela AST, impossibilitando erros de sintaxe).
2. **Verificação estática imediata:** o compilador valida tipos lineares, IFC (`Segredo`/`NaoConfiavel`) e `@orcamento` antes de exibir ou injetar o código via *hot-swap*.
3. **Projeção instantânea:** o código gerado aparece no idioma ativo do editor (`#idioma(pt)` ou `#lang(en)`), mantendo o mesmo hash canônico no repositório.