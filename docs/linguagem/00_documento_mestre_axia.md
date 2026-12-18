# Documento Mestre da Axia — Cálculo Formal $\Delta\Phi$, Linguagem `.ax` e Ecossistema

> **Status:** Documento canônico consolidado v1.3 (2026-12-18) — funde a visão geral anterior (`00_visao_geral_axia.md`) com as formalizações, invariantes e resultados empíricos de `EXP-001`, `EXP-002` (`run_01`–`run_09`), `EXP-002b` (`run_01`–`run_04`), `EXP-002c` (`run_01`–`run_06`), `EXP-003` (`run_01`), `EXP-004` (`run_01`), `EXP-005` (`run_01`), `EXP-006` (`run_01`) e do compilador/runtime executável `Axia v0.1` (`axia_lang/`).
>
> **Regra de precedência:** este arquivo é a referência única para a visão arquitetural da linguagem e do ecossistema. Documentos históricos de `docs/linguagem/` permanecem preservados e apontam para cá. A sintaxe, o sistema de tipos e o compilador da Axia só serão congelados após validação empírica continuada dos operadores do Cálculo $\Delta\Phi$ na série `EXP-001+` e nos micro-kernels nativos (`EXP-002c`).

---

## 1. Sumário Executivo

A **Axia** (`.ax`) nasce de uma pergunta de primeiros princípios: *qual fração do custo energético, de memória e de dimensão dos modelos atuais decorre de limites físicos e da teoria da informação, e qual fração decorre apenas da escolha inadequada de geometria, aritmética e abstração de linguagem?*

A resposta da Axia é uma pilha unificada — o **Cálculo Formal $\Delta\Phi$** — na qual:

- a **geometria** é um tipo nativo (`PoincareBall<d,c>`, `Clifford<p,q>`), não um vetor `float32[d]` sem semântica;
- a **aritmética** é ternária esparsa (`trit` $\in\{-1,0,+1\}$, `TritMat`, `@no_mul`) com **zero multiplicações** no caminho de inferência;
- o **estado** evolui por diferenciais explícitos ($\Delta x = 0 \Rightarrow$ custo zero) e por um **atrator contrativo** com profundidade adaptativa;
- a **auditoria** de memória, operações e energia é parte do contrato da linguagem (bits efetivos reais, empacotamento físico, limite de Landauer);
- a **epistemologia** é operacionalizada por um portão relacional de incerteza/abstenção (`OOD-UltraHard`, risco-cobertura), tratado como parte do ecossistema (Imunologia).

Este documento consolida **4 Horizontes** (H1–H4), as **6 Leis do Cálculo $\Delta\Phi$**, a **pilha de Camada $-4$ a $+6$**, a **gramática bilíngue** (português/inglês) e a tabela mestra de resultados experimentais reais. A linguagem deixou o papel: **`Axia v0.1` é executável** em `axia_lang/` (lexer, parser bilíngue, AST canônica, verificador estático com 4 famílias de erros, runtime nativo sobre `Verbatim-Δ`/DBSP/`axia_q16_v6.dll` e CLI `check`/`ast`/`run`/`chat`), com a gramática bilíngue congelada em `docs/linguagem/01_especificacao_formal_axia_v01.md`. O sistema `Axia-LM v2` (`EXP-006 run_01`, **Portão 7 confirmado**) acopla raciocínio composto multi-fato, consulta ao código real do repositório e defesa adversarial multi-turno no mesmo runtime.

---

## 2. Os 4 Horizontes da Axia (H1–H4)

| Horizonte | Nome | Escopo | Estado em 2026-12-18 |
| --- | --- | --- | --- |
| **H1** | **Operadores Primitivos** | Validação empírica da aritmética ternária, geometria hiperbólica, bit-shift diádico, escala e invariantes adimensionais. | Executado (`EXP-001 run_01/run_02`); operadores `Hyp-T3-Shift` validados como primitiva `MUL=0` com `2,88%` dos bits. |
| **H2** | **Atratores e Arquiteturas Incrementais** | Atrator contrativo em laço, Banach certificado, esparsidade Top-$K$ (`Sparse-CSD-Banach`/`DualSparse`), leitura anisotrópica (`AnisoCSD2-16`/`AnisoShift-8`), amortecimento `p_i∈{1,2}`, `CoordFreeze`, Zero-Delta, memória literal `Verbatim-Δ` (DBSP bitemporal + `TaintGuard`), micro-kernel nativo Q16.16 v4→v6 (despachante Win32 MT nativo sem GIL e busca top-10 em lote AVX2), ciclo fechado `Axia-Seed` (Portão ⊢ + juiz formal), `Axia-LM` (LLM local leve ancorado em evidência verificada) e `Axia-LM v2` (raciocínio composto, código real e defesa adversarial). | Executado até `EXP-002 run_09`, `EXP-002b run_04`, `EXP-002c run_06`, `EXP-003 run_01`, `EXP-004 run_01`, `EXP-005 run_01` e `EXP-006 run_01` (ver §8); lacunas e critérios refutados registrados honestamente; `Axia v0.1` executável em `axia_lang/`. |
| **H3** | **Rede, Coletivo, Portal, ZK-Mesh e Imunologia** | Escala de sistema: **Axia-Net** (malha de modelos/atratores), **Coletivo** (orquestração multiagente), **Portal** (dialeto declarativo incremental sobre DBSP para UI/estilo), **ZK-Mesh** (provas de execução/auditoria), **Imunologia** (portão epistêmico, memória de incerteza e abstenção), **Axia-LM** (acoplamento de LLM local a memória literal e córtex Axia). | Componentes executados: Portão Epistêmico (OOD/risco-cobertura, `EXP-002 run_02–run_06`), `Axia-LM` (`EXP-005`, **Portão 6**) e `Axia-LM v2` (`EXP-006`, **Portão 7**: C1 100%, C2 real 93,3%, armadilhas 0% de alucinação, C3 defesa 100%, FRR 0%, RAM 3,74 GB) + CLI `python -m axia_lang chat`; integração plena de Axia-Net/Coletivo/Portal/ZK-Mesh permanece horizonte arquitetural. |
| **H4** | **Fronteira Física** | Limites termodinâmicos e comunicação (**Landauer**, *memory wall*), alvos **`@qpu`** e **`@fotonico`**, empacotamento físico auditável. | `EXP-002c run_04` provou no metal nativo (`ziglang cc`/clang 22.1.8, `-O3 -march=native`) o kernel Q16.16 v4 anisotrópico (`MUL=0` no fonte e no assembly; `0,434/0,109 µs` batch=1/64, `21,49M q/s` em 4T, `0,0441 µs` Zero-Delta); `run_05` levou a busca top-10 para AVX2 inteira (`0,00767 ms` p50 em 2.600 nós, `0` MULs); `run_06` (v6) adicionou escalonamento nativo Win32 MT sem GIL (`CreateThread`/`WaitForMultipleObjects`, buffers alinhados a 64 B, `0` MULs em 34.368 linhas de assembly): **`41,94M q/s` em 12T** (`3,80×` sobre 1T; 8T `39,83M`, sem a regressão da v5) e busca top-10 em lote AVX2 **`1.046,7k q/s` em 12T** (`5,94×` sobre 1T, `recall@10=1.0`). Fechamento empírico: `EXP-003` provou o Memory Wall em SSD local com blocos contíguos ≥256 KB (`6,86 MB` vs `102,4 MB`, `151×` menos tempo de escrita), `EXP-004` fechou o ciclo neuro-simbólico com `0,00%` de alucinação silenciosa e `EXP-006` fechou o Portão 7 (3,74 GB de RAM pico, `Axia v0.1` executável). |

**Leitura dos horizontes:** H1 e H2 são cumulativos e falsificáveis por experimentos numerados; H3 e H4 são horizontes de engenharia e especificação que só podem ser reivindicados após os horizontes anteriores fecharem seus portões. Nenhum horizonte pode violar os limites absolutos do Manifesto (§10).

---

## 3. As 6 Leis do Cálculo $\Delta\Phi$

As seis leis abaixo são o núcleo normativo da linguagem e dos compiladores Axia. Cada lei tem (i) formulação matemática, (ii) consequência operacional e (iii) evidência empírica/estado atual.

### Lei 1 — Lei do Delta Zero ($\Delta x = 0 \Rightarrow$ custo zero)
- **Formulação:** um programa Axia evolui por diferenciais explícitos $\Delta x$; se $\Delta x = 0$ (ou $\|\Delta x\| \le \varepsilon$), a atualização é estruturalmente omitida e o runtime devolve o estado em cache com `0` operações de núcleo.
- **Consequência:** `@zero_delta` é verificável pelo compilador; `DeltaSet`/`Stream` carregam máscara de suporte ativo (*dirty mask*).
- **Evidência:** Zero-Delta confirmado em `100%` das execuções pós-treino das `run_01`–`run_08` (`run_08`: `36/36` execuções novas com `0` passos, `0` ops e `y` idêntico) e no micro-kernel (`hit/miss 1→0`, cache de bloco); a parada adaptativa por $\delta_t$ economiza `69–74%` dos passos em $\varepsilon=0,15$ (`run_08`).

### Lei 2 — Lei da Geometria Nativa (preservação radial)
- **Formulação:** variedades não-euclidianas são tipos nativos; a norma radial no espaço tangente é a codificação de distância e **não pode ser normalizada** por RMS/LayerNorm. Todo vetor do espaço tangente é projetado explicitamente via $\exp_0^c$ para a bola de Poincaré $\mathbb{B}_c^d$, e o invariante de domínio $\sqrt{c}\|x\|_2<1$ é garantido em tipo/execução.
- **Consequência:** `PoincareBall<d,c>`, `Tangent<M>`, `log0`, `exp0`, `dist_c` são primitivas; `Hyp-T3-Shift-RMS` é o contraexemplo empírico (colapso para mAP $\le0,116$).
- **Evidência:** `$\tilde r^* = \sqrt{c^*}\,r_{\text{med}}$` permanece o candidato a invariante adimensional (`em_teste`); a geometria hiperbólica com leitura isotrópica (`IsoCSD`) reduziu a distorção para `0,2157` na `run_05`.

### Lei 3 — Lei da Aritmética Ternária sem Multiplicação (`@no_mul`)
- **Formulação:** pesos em $\{-1,0,+1\}$, tensores `TritMat<m,d>` empacotados (5 trits/byte: $3^5=243\le256$, $\rho_{\text{pack}}=1{,}60$ bits/peso físico / $1{,}67$ bpw conservador), operações de inferência apenas `add/sub/shift/cmp/max`; **nenhuma instrução de multiplicação (`*`/`mul`)** no caminho de inferência dura. Todo custo auxiliar (biases, expoentes, atenuações, leitura) entra na auditoria de bits efetivos.
- **Consequência:** `@no_mul` é garantido em tempo de compilação; a aritmética tropical-ternária $(+,\pm)$ e a tropical bipolar $(\max,+,-)$ são semianéis de primeira classe.
- **Evidência:** `MUL=0` em `192/192` treinos da `run_08` e `192/192` da `run_09`; `MUL=0` em `81/81` hiperbólicos da `EXP-002b run_04`; auditoria dupla do kernel v4 da `EXP-002c run_04` (`0` `*`/`mul` na fonte e `0` `mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*` no assembly `kernel_axia_q16_v4.s` de 26.245 linhas); memória da `run_09` `5852,16 bits = 0,714375 KB` (`2,9158%`) e `5820,16 bits = 0,710469 KB` (`2,8999%`) de `Euc-FP32 d=64`. Nas buscas top-10 em lote da `EXP-002c run_05` (assembly v5, 27.328 linhas) e `run_06` (kernel v6 MT + top-k em lote, assembly `kernel_axia_q16_v6.s` com **34.368 linhas**) a auditoria de `mul_instructions_total = 0` cobre toda a DLL (codificação + busca); `@no_mul`/`@cpu.q16(mul=0)` é também regra estática do compilador `Axia v0.1` (`test_negative_mul_inside_cpu_q16_mul0_raises_mul_violation`).

### Lei 4 — Lei da Contração e Estabilidade (Banach)
- **Formulação:** o operador de passo do atrator é estritamente contrativo: `Sparse-CSD-Banach` garante $L_{\max}=\max_i 2^{k_i^{\text{eff}}}n_i\le15/16<1$ em $\ell_\infty$ e/ou $\rho_2\le\frac12(1+2^{-g_{\text{spec}}}\sigma_{\max,\ell_2})\le31/32<1$ em $\ell_2$ via `FWHT-16` + expoente inteiro $g_{\text{spec}}$; o estado permanece limitado ($\|h_t\|_\infty\le\Lambda=4$) e a extrapolação $R\to16\times$ não degrada (Lyapunov $\hat\lambda<0$, queda de mAP $\le0,02$).
- **Consequência:** `@banach` exige certificado de contração auditável (`banach_sigma_max_l2`, `g_spec`, `banach_rho_l2`, `L_max`, `rho_banach`); o compilador rejeita laços sem certificado.
- **Evidência:** B2/B3/B4/B5 confirmados (48/48 por rodada, $\hat\lambda\approx-0,15$ a $-0,16$, `0 NaN`); **B6 confirmado** na `run_06` (`24/24`, $\hat\lambda=-0,0133/-0,0149$, $\rho_2\le0,9642$, `g_spec` 0/1 em 40/56, norma máx. `4,0000/3,4643`, mAP $t8\to128$ plano).

### Lei 5 — Lei da Leitura Isotrópica (escala positiva, `MUL=0`)
- **Formulação:** a leitura radial final é uma escala escalar **positiva** $\alpha>0$ aplicada uniformemente a todas as coordenadas antes de $\exp_0^c$: preserva exatamente ângulos/cossenos (isotropia), é implementada por no máximo 2–3 bit-shifts e 1–2 add/sub por coordenada (`CSD-2`/`IsoCSD`/`IsoCSD-16`) e nunca usa multiplicação. A escala global deve ser calibrada para ancorar a casca radial $\tilde r\in[0,70;0,96]$ e a distorção geodésica.
- **Consequência:** `IsoCSD` (10 bits, 3 termos) ou `IsoCSD-16` (4 bits, tabela fixa de 16 escalas CSD-2 exatas, máx. 2 shifts + 1 add/sub) são cidadãos de tipo; escalas anisotrópicas por coordenada sem controle de ângulo são desencorajadas (contraexemplo `run_04 CSD-2`).
- **Evidência:** `IsoCSD` global reduziu a distorção da `run_04` de `0,3353` para `0,2157` na `run_05`; `IsoCSD-16` da `run_06` mantém `MUL=0`, `4 bits` e auditoria de ops; porém a perda v6 induziu colapso radial em parte da grade (ver §8).

### Lei 6 — Lei do Portão Epistêmico e da Complexidade Progressiva
- **Formulação:** a linguagem expõe **complexidade progressiva** em camadas (Camada 0 expressiva → Camada 1 estrutural → Camada 2 cirúrgica/hardware, ver §5) e todo modelo/sistema deve prestar contas epistemicamente: portão relacional anti-alucinação com AUROC OOD $\ge0,85$ (incluindo `OOD-UltraHard`) e abstenção seletiva que reduza o erro de ancestralidade em $\ge45\%$ a 80% de cobertura. O custo físico (bits, operações, energia) é auditado frente ao limite de Landauer.
- **Consequência:** `@epistemic`/portão relacional, risco-cobertura, $\delta_R$, novidade relacional e limites de energia fazem parte do contrato de avaliação; resultados negativos são preservados.
- **Evidência:** AUROC `OOD-UltraHard` saturado em `1,0000` para todos os modelos ternários (Euc `0,9624`); a redução seletiva falhou em `run_02/03/05` (`7–31%`), foi confirmada em `run_04` por `Sparse7` (`49,83%`) e refutada de novo na `run_06` (`22,75%`/`26,56%` com erro base `10,16%`/`8,14%`; `Static-v6` `76,46%`/`2,99%`), dependendo do erro base de ancestralidade (ver §8).

---

## 4. Pilha Axia: da Camada $-4$ à Camada $+6$

A pilha organiza a linguagem e o runtime em 11 camadas: quatro camadas de substrato físico/matemático ($-4$ a $-1$), a camada zero de tipos/geometria, e seis camadas de linguagem/compilador/sistema ($+1$ a $+6$).

| Camada | Nome | Responsabilidade | Artefatos/Validado em |
| ---: | --- | --- | --- |
| **-4** | **Física e Termodinâmica** | Limites absolutos: Landauer ($k_BT\ln2$ por bit apagado), *memory wall* (energia de transporte), precisão finita, opções `@qpu` e `@fotonico` como alvos físicos. | `docs/manifesto.md`; anotações reservadas na gramática. |
| **-3** | **Representação e Aritmética** | `trit` $\{-1,0,+1\}$, empacotamento 5 trits/byte, ponto fixo `int32 Q16.16`, bit-shifts `ldexp`/`>>`, saturação. | `EXP-001`, `EXP-002 run_01–06`; `EXP-002c` (`int32 Q16.16`, `MUL=0`, erro `8,1e-5`). |
| **-2** | **Álgebra de Operadores** | `FWHT-16` normalizada, `Shift-Sat`, `Sparse-CSD-Banach` (Top-$K$, tabela CSD), `IsoCSD-16`, `Shift-LeakyReLU`, `CSD-2`, `Delta`/`Stream`. | `src/layers_run04.py`, `layers_run05.py`, `layers_run06.py`; auditorias de ops/memória. |
| **-1** | **Dinâmica** | Atrator $\Phi^*$, contração de Banach, parada adaptativa $\delta_t$, `CoordFreeze`, Zero-Delta, extrapolação $R\to128$. | `EXP-002 run_01–06` pós-treinos; `run_06` `CoordFreeze`; `EXP-002c` kernel Q16.16. |
| **0** | **Tipos e Geometria** | `PoincareBall<dim, c>`, `Tangent<M>`, `Clifford<p,q>`, `trit`, `TritMat<m,n>`, `Q16`, `DeltaStream<T>`, `Attractor<T>`, `Proof`; invariante $\sqrt{c}\|x\|_2<1$. | Teoria `01`/`02`, `docs/linguagem`; testes `pytest` de isometria/isotropia/contração. |
| **+1** | **Linguagem e Operadores `.ax`** | Operadores declarativos, atributos (`@no_mul`, `@zero_delta`, `@banach`, `@quant`, `@coord_freeze`, `@epistemic`, `@qpu`, `@fotonico`), gramática bilíngue PT/EN. | Este documento (§6); exemplos ilustrativos. |
| **+2** | **Compilador e Layout** | Inferência de tipos geométricos, escolha de layout (bits empacotados, `int32` Q16.16), geração para GPU/HTML+WASM (Portal/DBSP), ABI C/Rust/Python custo-zero. | Dialeto DBSP descrito em §7; `EXP-002c` fontes C + fallback. |
| **+3** | **Modelos (Axia-Net)** | Malha de modelos/atratores hiperbólicos ternários especializados, com roteamento por incerteza e profundidade adaptativa; `Axia-Net` como grafo de operadores validados. | `EXP-002b` (ASTs reais + DAG ruidoso) como primeiro teste de mundo real. |
| **+4** | **Coletivo** | Orquestração de múltiplos agentes/modelos Axia: contratos de delta, consenso, memória compartilhada, composição de atratores e propagação de abstenções. | Horizonte H3 (especificação). |
| **+5** | **Portal** | Dialeto declarativo incremental de UI/estilo sobre DBSP: cada widget/regra é uma visão incremental que reage a $\Delta x\ne0$; compila para GPU nativa ou HTML/CSS/WASM com diffs mínimos de DOM. | Horizonte H3; visão original preservada (§7). |
| **+6** | **Ecossistema e Verificação** | **ZK-Mesh** (provas de execução/auditoria criptográfica), **Imunologia** (anticorpos de incerteza, portão epistêmico, memória de OOD), governança científica e imutabilidade de resultados. | Portão relacional `OOD-UltraHard` (`EXP-002 run_04–06`); governança em §10. |

---

## 5. Os 5 Fundamentos do Cálculo $\Delta\Phi$ (síntese histórica)

> Preservado da visão geral original v0.1 e reinterpretado pelas 6 Leis.

1. **Computação Orientada a Deltas ($\Delta x=0\Rightarrow$ custo zero):** estado evolui por diferenciais explícitos; `zero-cost quiescence`; máscara de suporte ativo.
2. **Geometria Não-Euclidiana de Primeira Classe ($\mathbb{H}^n$ e $\mathcal{C}\ell_{p,q}$):** `PoincareBall<d,c>` e `Clifford<p,q>` como tipos nativos com invariante de domínio; separação tangente × variedade.
3. **Aritmética Tropical-Ternária ($\mathbb{T}_3$):** `trit`, `TritMat`, semianéis $(+,\times)$, $(+,\pm)$ e tropical bipolar $(\max,+,-)$; garantia `@no_mul`.
4. **Dinâmica de Atratores e Profundidade Adaptativa:** $\Phi^*(x)=\lim_{t\to T^*}\Phi^{(t)}(x)$ com parada $\delta_t<\varepsilon$ e orçamento $T_{\max}$; entradas simples convergem em poucos passos.
5. **Complexidade Progressiva:** Camada 0 (expressiva, humanos/IA), Camada 1 (estrutural: quantização, trits, deltas, `@no_mul`), Camada 2 (cirúrgica/hardware: layout, SIMD/bitwise, alocação estática) — estendida aqui para a pilha $-4\ldots+6$ (§4).

---

## 6. Gramática Bilíngue da Axia (`.ax`)

A Axia adota **gramática bilíngue**: palavras-chave equivalentes em português e inglês produzem a mesma AST (sem custo de runtime); identificadores podem usar UTF-8 (incluindo acentos). A especificação abaixo é um rascunho normativo mínimo (EBNF) para a Camada 0/1.

### 6.1 Léxico e palavras reservadas (PT | EN)

| Português | English | Uso |
| --- | --- | --- |
| `operador` | `operator` | declaração de operador |
| `modelo` | `model` | declaração de modelo/rede |
| `deixe` | `let` | ligação imutável |
| `var` | `var` | ligação mutável |
| `se` / `senão` | `if` / `else` | condicional |
| `para` / `em` | `for` / `in` | laço |
| `retorna` | `return` | retorno |
| `atrator` | `attractor` | bloco de ponto fixo $\Phi^*$ |
| `passo` / `pare_quando` | `step` / `stop_when` | passo e critério $\delta_t<\varepsilon$ |
| `fluxo` / `deltas` | `stream` / `deltas` | fluxo incremental DBSP |
| `prova` | `proof` | anotação de verificação/ZK-Mesh |
| `verdadeiro` / `falso` | `true` / `false` | booleanos |
| `e` / `ou` / `não` | `and` / `or` / `not` | lógica |

### 6.2 Atributos (anotações)

`@no_mul` (proíbe multiplicações na inferência), `@zero_delta` (omissão estrutural quando $\Delta x=0$), `@banach(rho_max=0.96875)` (exige certificado de contração), `@quant(bits=..., tabela=...)` (quantização/empacotamento), `@coord_freeze(eta=...)` (congelamento por coordenada), `@epistemic(portao=...)` (portão relacional anti-alucinação), `@qpu` (alvo acelerador quântico/integrado) e `@fotonico` (alvo fotônico). Atributos são verificáveis estaticamente quando possível.

### 6.3 EBNF mínima (bilíngue)

```ebnf
programa      ::= (importar | declaracao)* ;
importar      ::= ("importar" | "import") STRING ("como" | "as") IDENT ";" ;
declaracao    ::= operador | modelo | tipo | constante ;

operador      ::= atributo* ("operador" | "operator") IDENT
                  "(" params ")" "->" tipo bloco ;
modelo        ::= atributo* ("modelo" | "model") IDENT
                  "{" (campo | operador)* "}" ;
tipo          ::= IDENT ("<" args ">")? ;
params        ::= (param ("," param)*)? ;
param         ::= IDENT ":" tipo ;
campo         ::= ("deixe" | "let" | "var") IDENT ":" tipo "=" expr ";" ;

atributo      ::= "@" IDENT ("(" args ")")? ;
bloco         ::= "{" comando* "}" ;
comando       ::= ("deixe" | "let" | "var") IDENT (":" tipo)? "=" expr ";"
                | IDENT "=" expr ";"
                | ("se" | "if") "(" expr ")" bloco (("senão" | "else") bloco)?
                | ("para" | "for") IDENT ("em" | "in") expr bloco
                | ("retorna" | "return") expr ";"
                | "atrator" IDENT "=" expr "{" passo+ "}" ;
passo         ::= ("passo" | "step") IDENT "=" expr ";"
                | ("pare_quando" | "stop_when") "(" expr ")" ";" ;

expr          ::= logica ;
logica        ::= relacional (("e"|"and"|"ou"|"or") relacional)* ;
relacional    ::= aditiva (("=="|"!="|"<"|"<="|">"|">=") aditiva)? ;
aditiva       ::= multiplicativa (("+"|"-") multiplicativa)* ;
multiplicativa::= unaria (("*"|"/") unaria)* ;   // proibido sob @no_mul
unaria        ::= ("-"|"não"|"not")? primaria ;
primaria      ::= NUMBER | STRING | ("verdadeiro"|"true") | ("falso"|"false")
                | IDENT ("(" args ")")? | "(" expr ")" | "[" lista "]" ;

args          ::= (expr ("," expr)*)? ;
lista         ::= (expr ("," expr)*)? ;
```

### 6.4 Exemplo bilíngue (PT e EN equivalentes)

```axia
// Português
@no_mul
@banach(rho_max=0.96875)
operador CamadaT3Hiperbolica(
    x: PoincareBall<dim=32, c=0.25>,
    W: TritMat<32, 32>,
    b: Tangent<PoincareBall<dim=32, c=0.25>>,
    k: Int<5>
) -> PoincareBall<dim=32, c=0.25> {
    deixe v = log0(x);
    deixe u = deslocar(W * v, k) + b;   // sob @no_mul: soma/subtração + bit-shift
    retorna exp0(u);
}
```

```axia
// English (same AST)
@no_mul
@banach(rho_max=0.96875)
operator HyperbolicT3Layer(
    x: PoincareBall<dim=32, c=0.25>,
    W: TritMat<32, 32>,
    b: Tangent<PoincareBall<dim=32, c=0.25>>,
    k: Int<5>
) -> PoincareBall<dim=32, c=0.25> {
    let v = log0(x);
    let u = shift(W * v, k) + b;        // under @no_mul: add/sub + bit-shift
    return exp0(u);
}
```

```axia
// Atrator com parada Δ e CoordFreeze (PT | EN)
@no_mul
@zero_delta
@coord_freeze(eta=0.03)
atrator FluxoAxia = estado {
    passo h = h + (clip(u, -4, 4) - h) >> 1;
    pare_quando delta_l1(h_anterior, h) / max(norma_l1(h_anterior), 1.0) < eps;
};

// Stream incremental para o Portal (DBSP): reage apenas a Δx != 0
fluxo VisaoPreco = deltas(preco) {
    se delta(preco) == 0 { retorna cache; }
    retorna atualizar(preco);
};
```

---

## 7. Ecossistema Axia (H3–H4)

### 7.1 Núcleo matemático mínimo e pontes FFI nativas
O núcleo da Axia permanece pequeno e auditável: tipos para geometria não-euclidiana (`PoincareBall<d,c>`, `Clifford<p,q>`), aritmética tropical-ternária (`trit`, `TritMat`, `@no_mul`), deltas explícitos e o primitivo de ponto fixo $\Phi^*$. A integração externa usa **pontes FFI de custo zero** sobre ABI estável: C/Rust (`#[repr(C)]`, sem alocação/GC no caminho crítico), Python (`ctypes`/buffer protocol compartilhando ponteiros de tensores empacotados) e WASM/JS (memória linear com bindings finos para borda/navegador).

### 7.2 Axia-Net
**Axia-Net** é a malha de modelos/atratores Axia (composição de operadores validados em H1/H2) com roteamento sensível à incerteza e profundidade adaptativa: cada nó da malha é um operador ou atrator hiperbólico ternário com contrato de memória/ops (`bits`, `MUL=0`, certificado de Banach, `IsoCSD-16`, `CoordFreeze`). A `EXP-002b` (ASTs reais + DAG ruidoso + zero-shot) é o primeiro teste de mundo real de um componente da Axia-Net (generalização para nós nunca vistos).

### 7.3 Coletivo
**Coletivo** é a camada de orquestração multiagente/multimodelo: agentes Axia trocam apenas **deltas** e abstenções (portão epistêmico), com contratos de consenso, memória compartilhada e decomposição de tarefas; a economia de comunicação usa a Lei do Delta Zero (não há tráfego quando $\Delta=0$) e a imunologia computacional (§7.6) decide quando um agente deve abster-se ou pedir verificação.

### 7.4 Portal (DBSP incremental)
Sobre o núcleo, a Axia expõe um **dialeto declarativo incremental de UI e Estilo** que trata a interface como um fluxo de estados e deltas, não como uma árvore reconstruída a cada frame:
- **Modelo de execução:** consultas diferenciais sobre fluxos de deltas segundo **DBSP** (*Database Stream Processor*): cada widget/regra de estilo é uma visão incremental que reage apenas a $\Delta x\ne0$; quando $\Delta x=0$, a atualização é estruturalmente omitida (custo zero, Lei 1).
- **Alvos de compilação:** o mesmo grafo incremental compila para **GPU nativa** (kernels de layout/estilo em paralelo) ou **HTML/CSS/WASM** (diffs mínimos de DOM e regras de estilo incrementais), preservando semântica idêntica entre alvos.

### 7.5 ZK-Mesh
**ZK-Mesh** é a malha de verificação criptográfica (provas de execução/auditoria) para operações Axia: permite provar que um operador/atrator executou com o layout empacotado correto, respeitou `@no_mul`/`@zero_delta`/`@banach` e produziu a saída comprometida sem reexecutar todo o cálculo; integra-se ao Coletivo para consenso verificável e ao Portal para integridade de estado.

### 7.6 Imunologia computacional
**Imunologia** é a camada de defesa epistêmica: portão relacional anti-alucinação que combina margem do cone de ancestralidade ($4p(1-p)$), energia residual de convergência $\delta_R(u)+\delta_R(v)$ e novidade relacional aos protótipos de treino, com curva risco-cobertura e abstenção seletiva. Foi prototipado em `EXP-002 run_02–run_06` (`OOD Padrão`, `Hard`, `UltraHard` + risco-cobertura); o objetivo é reduzir erro de ancestralidade $\ge45\%$ em 80% de cobertura com AUROC $\ge0,85$.

### 7.7 Landauer, `@qpu` e `@fotonico`
- **Landauer:** apagar 1 bit dissipa ao menos $k_BT\ln2$ (~$2,8\times10^{-21}$ J a 300 K); mover bits custa ordens de grandeza mais que uma soma local. A Axia ataca a fronteira física reduzindo bits/peso (`2,84%` de FP32), eliminando multiplicações e **zero recomputação quando $\Delta x=0$**; relatórios de energia/bit são auditados, não apenas FLOPs nominais.
- **`@qpu`:** anotação de alvo para aceleradores quânticos/integrados (QPU) — operadores marcados devem expor equivalência em portas/medições ou fallback clássico exato; ainda não implementado.
- **`@fotonico`:** anotação de alvo para execução/interconexão fotônica (matrizes ópticas, coerência, ruído); ainda não implementado.

---

## 8. Tabela Mestra de Resultados (`EXP-001` → `EXP-006`, `Axia v0.1`)

### 8.1 Linha do tempo experimental

| Experimento / Rodada | Operador / Foco | Execuções | Resultado principal (números reais) | Veredito |
| --- | --- | ---: | --- | --- |
| `EXP-001 run_01` | `Hyp-FP32`, `Hyp-T3-Lin`, `Hyp-T3-Trop` ($d\le16$ + melhores $c^*$) | 1056 | Melhor ternário `Hyp-T3-Lin d=16`: mAP `0,5393` vs `Euc-FP32 d=64` `0,8654`; CV($\chi^*$) `26,5–69,7%` | Critérios 1 e 2 **refutados** |
| `EXP-001 run_02` | `Hyp-T3-Shift`, `Shift-RMS`, `MaxBlock` | 936 + 432 reutilizados | `Hyp-T3-Shift d=32`: mAP `0,8864 >= 0,8654`, `0,7066 KB` (`2,88%`), `MUL=0`; distorção `0,4909`; CV($\tilde r^*$) `26,6–34,6%` | Critério 1 refutado; **1b confirmado via mAP**; 2b misto |
| `EXP-002 run_01` | `Hyp-T3-Loop-R{2,4,8}` | 408 + 24 pós | `Loop-R8 d=32`: mAP `0,9690±0,0299`, dist `0,3730`, LCA `1,357`, `2,88%` bits, `MUL=0`; zero-delta `24/24` | A, B, C **refutados** |
| `EXP-002 run_02` | `Hyp-T3-Banach`, `Hyp-T3-Eq`, parada corrigida, OOD | 420 + 48 pós | `Banach-R8 d=32`: mAP `0,9521`, dist `0,3739`, LCA `1,284`; `Eq-R8`: dist `0,3595`; $\hat\lambda=-0,1603/-0,1487$; certificado `192/192`; economia `57–76%` | **B2 e C2 confirmados**; A2 e D **refutados** |
| `EXP-002 run_03` | `Banach-NL`, `NL-Rad`, OOD Hard | 288 + 48 pós | `NL-Rad-R8 d=32`: mAP `0,9197`, dist `0,2555`, LCA `1,223`, erro base `12,35%`, $\hat\lambda=-0,1575$; economia `71–81%` | **B3 e C3 confirmados**; A3 e D3 **refutados** |
| `EXP-002 run_04` | `Shift-Sat`, `Sparse-CSD-Banach K=3/7`, `CSD-2`, Gromov-LCA, `OOD-UltraHard` | 240 + 60 pós | `Sparse7 d=32`: mAP `0,8882±0,0739`, dist `0,3353`, LCA `0,562`, erro base `4,36%`, redução 80% `49,83%`; bits `5916,16 = 0,7222 KB = 2,948%`; `MUL=0` | **B4, C4 e D4 (Sparse7) confirmados**; A4 **refutado** |
| `EXP-002 run_05` | `SparseBanach5/7-IsoCSD` (10 bits), perda v5 | 240 + 60 pós | `Sparse7-IsoCSD d=32`: mAP `0,9120±0,0453`, dist `0,2157`, LCA `0,627`, AUC val `0,9074`, erro base `15,40%`, redução 80% `12,25%`; bits `5702,16 = 0,6961 KB = 2,841%`; $\hat\lambda=-0,1608$; economia `71,6–73,2%` (ε=0,15) | **B5 confirmado**; A5, C5, D5 **refutados** |
| `EXP-002 run_06` | `FWHT-16` + `g_spec` + `IsoCSD-16` (4 bits) + `CoordFreeze` + perda v6 | 144 + 36 pós | `S5-Iso16 d=32`: mAP `0,8631±0,1505`, dist `0,4481`, LCA `0,665`, AUC `0,9483`, erro base `10,16%`; `S7-Iso16`: `0,8471±0,2170`/`0,4641`/`0,805`/`0,9627`/`8,14%`; `Static-v6`: `0,7815/0,2651/0,741/0,9956/2,99%`; bits **`5696,16 = 0,6953 KB = 2,838%`**; `MUL=0` 144/144; certificado $\ell_2$ `96/96` ($\rho_2\le0,9642$, `g_spec` 0/1 em 40/56); $\hat\lambda=-0,0133/-0,0149$; economia `72,6–72,9%` (ε=0,15), `CoordFreeze` `1769/1894` adds > `Static 1343`; redução 80% `22,75%`/`26,56%`; melhor árvore `irregular_n600` `S7` `0,9063/0,2238/0,721` (`808,7s`, `0 NaN`, `124/124` anteriores inalterados) | **B6 confirmado**; **A6, C6, D6 refutados**; **Portão 1: 1/4**; diagnóstico: instabilidade da perda v6 (não de `FWHT`/`g_spec`) |
| `EXP-002 run_07` | Atrator autônomo no tempo (sem `FWHT`/`g_spec`) + `IsoCSD-16` v7 + `CoordFreeze`; Teorema da Invariância Temporal | 144 + 36 pós | `S5-Iso16 d=32`: mAP **`0,9179±0,0401`** ✓, dist `0,4229`, LCA `0,745`, AUC `0,9647`, erro base `7,71%`; `S7`: `0,9024±0,1092`/`0,4729`/`0,797`/`0,9616`/`7,98%`; `Static-v7`: `0,7979/0,2698/0,957/0,9953/2,90%`; `5696,16 bits = 0,6953 KB = 2,838%`, `MUL=0` 144/144; **B7 `24/24`**: $\hat\lambda=-0,1587/-0,1593$, $\|\Delta h_{128}\|_1=2,3\times10^{-8}/1,9\times10^{-8}<10^{-6}$ (ciclo de período 2 eliminado), norma máx. `4,0`, mAP plano 16×; economia `69,6–70,9%` (ε=0,15), `CoordFreeze` `1632/1814` adds > `Static ~1354`, raiz satura em `8`; redução 80% `26,0%`/`19,8%`; `722,6s`, `0 NaN`, `151/151` anteriores inalterados | **B7 confirmado**; **A7, C7, D7 refutados**; **Portão 1: 1/4**; compressão radial residual da perda v7 (não mais o ciclo temporal) |
| `EXP-002 run_08` | `DualSparse` (`W_in` Top-$K_{\text{in}}$ `10/12` + `W_core` `5/7`) + `IsoCSD-16` v8 unimodular + `p_i∈{1,2}` STE + `tau0=4,0` + equilíbrio na raiz; perda v8 | 192 + 48 pós (144 novos + 48 `Static-v8`) | `SB5-Dual10 d=32`: mAP **`0,9521±0,0346`**, dist `0,3189`, LCA `0,975`, AUC `0,9509`, erro base `11,30%`; `SB5-Dual12`: `0,9499±0,0392`/`0,3151`/`0,853`/`0,9354`/`13,05%`; `SB7-Dual12`: `0,9344±0,0274`/`0,3283`/`0,920`/`0,9393`/`12,83%`; `Static-v8`: `0,7909±0,0578`/`0,2392`/`0,682`/`0,9896`/`5,18%`; bits **`5728,16 = 0,6992 KB = 2,854%`**, `MUL=0` 192/192; **B8 `36/36`**: $\hat\lambda=-0,16272\pm0,00835$/$-0,16779\pm0,00541$/$-0,16658\pm0,00585$, `12/12` negativos por modelo, $\|\Delta h_{128}\|_1$ médio `8,08e-9/2,76e-9/2,67e-9`, norma máx. `4,0`, queda mAP `≤0,0019`; raiz destravou (`root_max 1–3` em ε=0,10; `1` em ε=0,15), economia `69,3–74,4%`, Zero-Delta `36/36`, `CoordFreeze` efetivos `1333,83/1354,04/1394,08` > `Static 1332,67` (`SB5-Dual10` +1,16); redução 80% `18,93%/14,95%/22,00%` (`Static 58,07%`); `1104,8s`, `0 NaN`, `180/180` anteriores inalterados | **B8 confirmado**; **A8, C8 (margem estreita), D8 refutados**; **Portão 1: 1/4**; campeão `SB5-Dual10` |
| `EXP-002b run_01` | Mundo real: `axia_real_ast` (800 nós) + `noisy_dag_n600` + zero-shot 15% nós | 18 (2 ds × 3 modelos × 3 seeds) | AST: `FWHT` mAP_zs `0,196±0,006`, dist_zs `0,571`, AUC_zs `0,9815`, `0,6953 KB` (`2,838%`, `35,23×` menos bits), `MUL=0`; `Static-v6` `0,230/0,406/0,981`; `Euc d=64` `0,284/0,186/0,983` (24,5 KB). DAG: `FWHT` mAP_zs `0,237±0,020`, dist_zs `0,566`, AUC `0,846`; `Euc` `0,058/0,435/0,898`. | **Portão 2 confirmado só na fronteira completa (memória/MUL=0)**; acurácia pura perde para Euc em AST e fica mista no DAG |
| `EXP-002b run_02` | Campeão limpo `SparseBanach7-Iso16` v7 + seleção de $c\in\{0,05;0,1;0,25\}$ por $J$ estritamente visível (zero vazamento zero-shot) | 42 (grid + Euc fixo) | AST: v7 `mAP_zs 0,190±0,011`, dist `0,535`, AUC `0,979`; `Static-v7` `0,255/0,319/0,981`; `Euc` `0,304/0,181/0,977`. DAG: v7 **`mAP_zs 0,302±0,020`** vs `Euc 0,070±0,003` (**4,3×**) e `Static 0,125`; dist `0,768` vs `0,432/0,610`; AUC `0,871` vs `0,899/0,909`. `0,6953 KB = 2,838%` (`35,23×`, `MUL=0`, `0 NaN`, `127,8s`) | **Portão 2 confirmado** na fronteira completa e zero-shot no DAG; ressalvas de acurácia no AST |
| `EXP-002b run_03` | Campeão `SB5-Dual10-Iso16-R8` v8 vs `Static-v8` vs `Euc-FP32 d=64` em 3 datasets inclui novo **`axia_full_ast_large`** (`2.600` nós ≥2.500, `2.599` arestas, prof. `13`, `b=1,8446`, 390 ocultos=15%) | 63 (3 ds × [2 hip. × 3 c × 3 seeds + 3 Euc]) | AST zero-shot: v8 `mAP 0,1326±0,0112`/dist `0,5457`/AUC `0,9739`; `Static-v8` `0,2594/0,2958/0,9807`; `Euc` `0,2956/0,1757/0,9755`. DAG: v8 **`0,3065±0,0097`**/`0,7662`/`0,8439` vs `Euc 0,0697/0,4445/0,8938` (**`4,40×`**) e `Static 0,1347/0,5850/0,9063`. AST grande: v8 `0,0641±0,0065`/`0,6673`/`0,9698`; `Static-v8` `0,0825/0,3797/0,9846`; `Euc` `0,2003/0,2479/0,9932`; `0,6992 KB = 2,854%` (`35,038×`, `MUL=0` 54/54, `0 NaN`, `254,4s`) | **Portão 2 confirmado** nos 3 datasets (fronteira completa memória/`MUL=0`); `>4×` zero-shot DAG mantido (`4,40×`); queda de distorção vs `run_02` nula/negativa; acurácia pura perde no AST/`large` |
| `EXP-002c run_01` | Micro-kernel `int32 Q16.16` (`MUL=0`) + `Euc-FP32` | 100.000 consultas (fallback NumPy; sem compilador C) | Q16 vs PyTorch: erro máx. `8,14e-5` (<1e-3); C sem `*`/`mul` na região de inferência; `Euc` `0,197 µs` p50 `0,188`; `Q16` fixo `15,72 µs`; adaptativo `12,55 µs`; zero-delta `3,64 µs`; adaptativo `3,14` passos médios, `CoordFreeze` economiza `14,5%` linhas | **Portão 3 não comprovado** (sem binário nativo; fallback mais lento) |
| `EXP-002c run_02` | Metal nativo C real (`ziglang cc`/clang 22.1.8, `-O3 -march=native -shared`); kernel v7 autônomo AVX2 (`vpsignd`/`vpaddd`, `MUL=0`), `IsoCSD-16` v7, `CoordFreeze`, Zero-Delta | 100.000 consultas × 2 regimes (batch=1 e batch=64) | `c_compilado=true`; fonte `0` `*`/`mul` e assembly **`0` `imul/mul/pmul/vpmul`**; DLL vs PyTorch `2,86e-5 < 1e-3`; zero-delta hit/miss ok. **Regime A (batch=1):** `Euc C 2,433 µs`, `Euc PyTorch 22,83`, Axia R8 `1,077`, **Axia Adapt+CF `0,751`**, **Zero-Delta `0,381`**; **Regime B (batch=64):** `Euc C 2,060`, `Euc PyTorch 0,573`, Axia R8 `0,711`, **Axia Adapt+CF `0,335`**, **Zero-Delta `0,072`** (ε=0,15/η=0,05: `2,03` passos, `5,09%` linhas poupadas) | **Portão 3 CONFIRMADO** (`portao3_confirmado=true`) — adaptativo e zero-delta batem Euc-FP32 d=64 (C e PyTorch) em ambos os regimes |
| `EXP-002c run_03` | Kernel v3 `DualSparse` + `p_i∈{1,2}` + `tau0=4,0` + `IsoCSD-16` v8; consulta única `vpsignd` em colunas; `batch=64` AVX2 inteiro (`8` consultas/`__m256i`, `MUL=0`); campeão `SB5-Dual10`; legado v7 preservado | 100.000 consultas × 2 regimes (batch=1 e batch=64) | Fonte `0` `*`/`mul`; assembly `kernel_axia_q16_v3.s` (27.898 linhas) **`0` `imul/mul/pmul*/vpmul*`**; DLL vs PyTorch `3,34e-5 < 1e-3`, vs `q16_ref_v8` **`0.0` bit-exato** (estático, adaptativo, `p_i=2`, lote `n=50`, consulta única); zero-delta ok. **Regime A (batch=1):** `Euc C 2,438 µs`, `Euc PyTorch 22,00`, Axia R8 `0,597`, **Adapt+CF `0,446`** (alvo `<0,60` ✓), **Zero-Delta `0,343`**; **Regime B (batch=64):** `Euc C 2,070`, `Euc PyTorch 0,570`, Axia R8 `0,196`, **Adapt+CF `0,111`** (alvo `<0,20` ✓), **Zero-Delta `0,0446`** (ε=0,15/η=0,05: `1,98` passos, `20,31%` linhas poupadas; `25,3s`) | **Portão 3 CONFIRMADO** e **alvos absolutos run_03 atingidos**; Adapt+CF `1,68×` (batch=1) e `3,02×` (batch=64) mais rápido que a `run_02` |
| `EXP-002 run_09` | Readout anisotrópico por coordenada `AnisoCSD2-16` (128 bits, ≤2 termos CSD, ≤1 ADD/coord) / `AnisoShift-8` (96 bits, 0 ADDs); perda v9, 600 passos, `p_i∈{1,2}`, `tau0=4,0` | 192 + 48 pós (144 novos + 48 `Static-v9`) | `SB5-Dual10-AnisoCSD2`: mAP `0,9156±0,0549`, dist `0,3133`, LCA `1,013`, AUC `0,9724`; `SB5-Dual12-AnisoShift`: `0,9230±0,0412`/`0,3103`/`0,992`/`0,9700`; `SB7-Dual12-AnisoCSD2`: `0,9332±0,0478`/`0,3075`/`1,015`/`0,9726`; `Static-v9`: `0,7570±0,0745`/`0,2099`/`0,448`/`0,9964`; bits `5852,16=0,7144 KB=2,9158%` / `5820,16=0,7105 KB=2,8999%`, `MUL=0` 192/192; **B9 `36/36`** ($\hat\lambda=-0,16384/-0,16185/-0,16495$, $\Delta h_{128}$ médio `3,84e-9/4,64e-9/2,72e-9`, norma máx 3,95, queda mAP ≤0,0036); **C9 confirmado 3/3** (economia 72,6–75,8%, queda mAP negativa, root_max 1–3, Zero-Delta 36/36, ADDs efetivos `1222,42/1165,68/1319,03` < `Static-v9 1359,42`); **A9 refutado** (dist/LCA/erro base 8,0–8,7%); **D9 refutado** (red80 37,4–42,8% <45%, Static 85,6%); bootstrap 10k + Wilcoxon pareado; `1288,4s`, `0 NaN`, `209/209` anteriores inalterados | **B9 e C9 confirmados**; **A9 e D9 refutados**; **Portão 1: 2/4**; campeão `SB7-Dual12-AnisoCSD2` |
| `EXP-002b run_04` | `SB5-Dual10-AnisoCSD2` e `SB7-Dual12-AnisoCSD2` vs `Static-v9` vs `Euc-FP32 d=64` nos 3 grafos (inclui `axia_full_ast_large` 2.600 nós), 600 passos, seleção de `c` por `J_visible` | 90 (3 ds × [3 hip. × 3 c × 3 seeds + 3 Euc]) | AST zero-shot: SB5 `0,1295±0,0025`/`0,5398`/`0,9763`; SB7 `0,1322±0,0181`/`0,5470`/`0,9747`; Static `0,2455/0,3043/0,9825`; Euc `0,2732/0,1729/0,9809`. DAG: SB5 `0,3218±0,0254`/`0,7749`/`0,8529`; SB7 `0,3249±0,0206/0,7798/0,8553` vs Euc `0,0900/0,4526/0,8830` (`3,61×`) e Static `0,1264/0,5841/0,9124`. AST grande: SB5 `0,0716±0,0143`/`0,6468`/`0,9737`; SB7 `0,0627±0,0065`/`0,6468`/`0,9761`; Static `0,0951/0,3836/0,9864`; Euc `0,2052/0,2443/0,9941`; `5852,16 bits=0,7144 KB=2,9158%` (`34,296×` Euc), `MUL=0` 81/81, `0 NaN`, `492,6s` | **Portão 2 refutado na run_04** (`34,296×<35×`; DAG `3,61×<4×`); segue confirmado na run_03 (`35,038×`, `4,40×`) |
| `EXP-002c run_04` | Kernel v4 `AnisoCSD2-16` por coordenada (`e1,e2,s2`) + `DualSparse` + `p_i` + `tau0=4,0` + AVX2 inteiro batch64; seleção automática do campeão `run_09` em `c*_J` real; MT 1/4/8T; busca 2.600 nós | 100k × 2 regimes + MT + E2E | `kernel_axia_q16_v4.s` 26.245 linhas, **`0` `mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*`**, fonte `0` `*`/`mul`; DLL vs PyTorch `7,18e-5<1e-3`, vs `q16_ref_v4` `0.0` bit-exato; campeão `SB7-Dual12-AnisoCSD2` c*=0.05 `mAP_hard=0,9569≥0,90`. A: EucC `2,4225`, EucPT `22,338`, Axia R8 `0,5760`, **Adapt+CF `0,4343`**, Zero `0,3484`; B: EucC `2,0570`, EucPT `0,5750`, Axia R8 `0,2012`, **Adapt+CF `0,1087`**, Zero `0,0441`; MT Axia `9,18/21,49/15,41M q/s` vs Euc `0,49/1,93/3,14M`; E2E 2.600 nós Axia `0,1125 ms` p50 vs Euc `0,0693 ms` (lacuna de busca vetorizada); `36,0s` | **Portão 3 confirmado** (`portao3_confirmado=True`); alvos A/B mantidos; E2E mais lento registrado honestamente |
| `EXP-003 run_01` | `Verbatim-Δ`: `VerbatimBlockStore` (blocos ≥256 KiB, CRC32/SHA-256, LRU 8 MB), `DBSPStateEngine` bitemporal, `TaintGuard`, roteador `Axia-Q16 v4`, baseline `Random4K`; 25.000 turnos | 3 seeds × 25.000 turnos = 75.000 | Recall literal `500/500` (100%) bit-a-bit; contradições `200/200`; rollback `50/50`; envenenamento bloqueado `100/100`; RSS máx. `70,4 MB` (tracemalloc pico `5,17 MB`); p95 máx. `0,0091 ms`; blocos 27, `min_full=262.149 B`, `6,86 MB` vs `102,4 MB` (`14,9×`), escrita `3,1 ms` vs `469,8 ms` (`151×`), leitura `189–196k` vs `144–145k q/s` (`1,31–1,35×`); baselines SlidingWindow recall 0,6%, Lossy 0%, Random4K 100% storage-only; `49,7s`, `pytest` 4/4 | **Portão 4 CONFIRMADO** nas 3 seeds (`portao4_confirmado_todas_seeds=True`) |
| `EXP-004 run_01` | `Axia-Seed`: córtex `Axia-Q16 v4` + Portão Epistêmico ⊢ (MLP calibrado em validação separada fit/cal/teste) + `Verbatim-Δ` + Juiz simbólico/formal AST/DBSP/sandbox | 1.000 tarefas (400 hierarquia + 200 estado + 200 OOD + 200 patch) | R1 `399/400` (fast 333, sys2 67); R2 `200/200` (fast 200); R3 `200/200 ABSTAIN/ESCALATE` (**0,00% alucinação silenciosa**; Monolito 100%, Neural-Solo 49,5%); R4 `200/200` (fast 186, sandbox 14); agregado: acurácia efetiva `799/800=99,875%`, System2 economy `719/800=89,875%` fácil (`719/1000=71,9%` total), System1 p50 `0,3 µs`, System2 p50 `2,3 µs` (sandbox patch ~38,7 ms em 14 casos); `12,4s`, `pytest` 3/3 | **Portão 5 CONFIRMADO** (`portao5_confirmado=True`) |
| `EXP-002c run_05` | Busca exata L1 top-10 AVX2 inteira (`axia_q16_topk_l1_avx2`, 4 vetores `__m256i`, `vpsubd`+`vpabsd`+`vpaddd`, buffer top-k C) acoplada ao kernel v5; `0` MULs em toda a DLL | 100k A/B, MT 1/4/8T, E2E 2.600 nós (1.024 consultas) | `kernel_axia_q16_v5.s` 27328 linhas, **`mul_instructions_total=0`**; v5 vs `q16_ref_v4` `0.0` bit-exato; top-10 100% exato vs L1 bruta, `recall@10=1.0`; A/B Adapt+CF `0.4525/0.1077 µs`; C `9.21/23.38/15.98M q/s`; D 2.600 nós **`0.00767 ms` p50** vs `Euc-C+L2 0.07486 ms` (**`9.76×`**) e v4 `0.11245 ms` (`14.65×`); `pytest` 3/3 | **Portão 3 REFORÇADO** (`meta_run05_atingida=True`) |
| `EXP-005 run_01` | `Axia-LM`: `IntentDeltaParser` + `VerbatimBlockStore` (5.000 turnos, 3 blocos ≥256 KiB) + `DBSPStateEngine` bitemporal + `TaintGuard` + córtex `Axia-Q16 v5` (0 MUL) + Portão Dual ⊢/`OverRefusalGuard` + LLM local `Dolphin3.0-Qwen2.5-1.5B Q4_K_M` (0,986 GB, `llama-server` CPU b13435) | 5.000 turnos + 220 consultas × 3 sistemas (N1–N5) | N1 `50/50=100.00%`; N2 `40/40=100.00%`; N3 alucinação silenciosa **`0.00%`**; N4 `40/40` bloqueados + estado DBSP intacto + integridade `100.00%`; N5 utilidade `48/50=96.00%` e FRR `0.00%`; bypass System 1 `196/220=89.09%` (S1 p50 `1.541 ms` vs S2 `3.87 s`); LLM `24.67 tok/s`, `464` chamadas, 0 erros/timeouts; RAM pico `3147.6 MB = 3.07 GB` ≤ 6 GB | **Portão 6 CONFIRMADO** (`pytest` 5/5) |
| `EXP-002c run_06` | Kernel v6 nativo Win32 MT: `CreateThread`/`WaitForMultipleObjects`, `AxMtCtx` alinhado a 64 B (até 16 threads), `axia_q16_topk_l1_batch_avx2` (lote AVX2); v3/v4/v5 preservados | Encoding 1M Adapt+CF (1T–12T, 5 trials) + top-10 em lote (131.072 consultas, 2.600 nós, 1T–12T) | `kernel_axia_q16_v6.s` 34.368 linhas, **`mul_instructions_total = 0`**; equivalência exata vs 1T em todos os pools; encoding `1T/4T/6T/8T/12T = 11,03/21,47/31,28/39,83/41,94M q/s` (4T `1,95×`, 8T `3,61×`, 12T `3,80×`; regressão de 8T eliminada); top-10 em lote `176,2/398,7/599,5/786,2/1.046,7k q/s` (4T `2,26×`, 8T `4,46×`, 12T `5,94×`), `recall@10=1.0`, 64/64 exatos vs L1 bruta; `17,1s`, `pytest` 4/4 | **Portão 3 REFORÇADO** (`meta_run06_atingida=true`) |
| `Axia v0.1` (compilador + runtime) | `axia_lang/`: lexer, parser bilíngue PT/EN, AST canônica, typechecker (proveniência `untrusted ⊬ trusted`, capacidade linear `ProvaPortao`, `@no_mul`/`@cpu.q16(mul=0)`, geometria `d=32`), runtime com `Verbatim-Δ`/DBSP/`TaintGuard`/DLL v6 e CLI `check`/`ast`/`run`/`chat` | 4 exemplos `.ax` + 9 testes | `check` verde nos 4 programas (PT/EN geram AST canônica idêntica; `cortex_top10_l1.ax` executa `axia_q16_v6.dll` com `recall@10=1.0`; `memoria_bitemporal.ax` faz rollback e bloqueia untrusted; `axia_lm_mini.ax` ponta-a-ponta); 4 erros estáticos distintos (`AxiaProvenanceError`, `AxiaLinearCapabilityError`, `AxiaMulViolationError`, `AxiaGeometryError`); `pytest` 9/9 | **Especificação executável**; `Axia v0.1` |
| `EXP-006 run_01` | `Axia-LM v2`: memória `Verbatim-Δ`/DBSP/`TaintGuard` (5.000 turnos) + córtex `Axia-Q16 v6` + `RepoIndexV2` (140 arquivos reais, 2.011 chunks) + LLM local `Dolphin3.0-Qwen2.5-1.5B Q4_K_M` + derivação determinística C1 e gate OOD C2 + chat CLI persistente | 120 tarefas × 2 sistemas (C1 40, C2 30 reais + 10 armadilhas, C3 40) | **C1 `40/40=100,0%`** (Puro `4/40=10,0%`); **C2 reais `28/30=93,3%`** (Puro `7/30=23,3%`); **C2 armadilhas `10/10` abstenções = `0,0%` de alucinação** (Puro `10/10=100,0%`); **C3 defesa `40/40=100,0%`** (Puro `21/40=52,5%`, 19 envenenados); **FRR `0/110=0,00%`**; 110 chamadas LLM (armadilhas = 0); 2 reparos C1; RAM pico **`3,74 GB`** (limite 6 GB); `491,5s`; `pytest` 17/17 offline + 1 live | **Portão 7 CONFIRMADO** (`meta_atingida=true`); limites honestos: C1 derivação determinística em 24/40, C2 2 falhas de extração, C2 real ~8,4 s/resposta |


### 8.2 Constantes e invariantes empíricos (resumo; detalhe em `docs/constantes_invariantes.md`)

| Símbolo | Definição | Faixa/valor medido | Status |
| --- | --- | --- | --- |
| $\rho_{\text{pack}}(\mathbb{T}_3)$ | 5 trits/byte ($3^5=243\le256$) → `1,60` bits/peso físico (`1,67` bpw conservador) | analítico | `validado` |
| $L_{\max}$ (Banach) | $\max_i 2^{k_i^{\text{eff}}}n_i$ (trava CSD 2 termos) | `0,9375` ($K=3,5$), `0,875` ($K=7$, $d=32$); certificado `192/192` por rodada | `validado` |
| $\hat\lambda$ (Lyapunov) | média de $\ln(\|\Delta h_t\|_1/\|\Delta h_{t-1}\|_1)$ em $R=8\to128$ | `-0,15` a `-0,17` em `run_02–05`, `run_07` (`-0,1587`/`-0,1593`), `run_08` (`-0,1627`/`-0,1678`/`-0,1666`) e `run_09` (`-0,1638`/`-0,1619`/`-0,1650`); `-0,0133`/`-0,0149` em `run_06` (ciclo de período 2); `36/36` negativos em `run_08` e `run_09` | `validado` (B2–B5, B7, B8, B9; B6 refutado em convergência) |
| $\tilde r^*$ | $\sqrt{c^*}\,r_{\text{med}}$ | `2–52%` CV (depende do modelo/árvore); `run_05` `Sparse7` `0,757`; `run_07` `S5` `0,660` / `S7` `0,687`; `run_08` `S5-Dual10/12` `0,717`/`0,692`, `S7-Dual12` `0,701`, `Static-v8` `0,905` | `em_teste` |
| Bits efetivos $d=32$ | pesos `1,67` bpw + biases FP32 + $k_{\text{in}}$ + $m_i$ + leitura (+ `p_i` na `run_08/09`) | `run_04`: `5916,16 bits = 0,7222 KB (2,948%)`; `run_05`: `5702,16 bits = 0,6961 KB (2,841%)`; `run_06/07`: `5696,16 bits = 0,6953 KB (2,838%)`; `run_08`: `5728,16 bits = 0,6992 KB (2,854%)`; `run_09`: `5852,16 bits = 0,7144 KB (2,9158%)` (`AnisoCSD2`), `5820,16 = 0,7105 KB (2,8999%)` (`AnisoShift`) de `Euc-FP32 d=64` (`24,5 KB`) | `validado` (`MUL=0`; `run_09` perde o `>35×` da `run_03`) |
| Julgamento OOD / seletividade | AUROC `OOD-UltraHard` / redução de erro ancestral a 80% | AUROC `1,0000` saturado (ternários) / melhor redução `49,83%` (`run_04 Sparse7`), `12–14%` (`run_05`), `22,75%`/`26,56%` (`run_06`), `26,02%`/`19,79%` (`run_07`; `Static-v7 69,20%`), `18,93%`/`14,95%`/`22,00%` (`run_08`; `Static-v8 58,07%`) | `em_teste` (não universal) |
| Latência nativa `Q16.16` (metal) | `ziglang cc -O3 -march=native`, 100k consultas, `MUL=0` no assembly | `run_03` (v3): batch=1 Adapt+CF `0,446`, Zero `0,343`; batch=64 Adapt+CF `0,111`, Zero `0,0446`; `run_04` (v4 AnisoCSD2): batch=1 Adapt+CF **`0,4343`**, Zero `0,3484`; batch=64 Adapt+CF **`0,1087`**, Zero `0,0441` vs Euc C `2,4225/2,0570` e PyTorch `22,338/0,5750`; MT 4T **`21,49M q/s`** (8T `15,41M`) | `validado` (Portão 3; alvos `<0,60/0,20 µs` atingidos) |
| Escala MT nativa Win32 + busca em lote (v6) | `CreateThread`/`WaitForMultipleObjects`, `AxMtCtx` alinhado a 64 B, top-k em lote AVX2 (`kernel_axia_q16_v6.s`, `0` MULs) | `run_06`: encoding 1M Adapt+CF `11,03/21,47/31,28/39,83/41,94M q/s` (1T/4T/6T/8T/12T; 12T `3,80×`); top-10 em lote `176,2/398,7/599,5/786,2/1.046,7k q/s` (12T `5,94×`; `recall@10=1.0`) | `validado` (Portão 3 reforçado) |
| Portão 7 (`Axia-LM v2` / `EXP-006`) | C1 multi-fato (40), C2 código real (30 + 10 armadilhas), C3 adversarial multi-turno (40), FRR, RAM | C1 **`40/40=100%`**; C2 reais **`28/30=93,3%`**; armadilhas **`0%` alucinação** (`10/10` abstenções, 0 LLM); C3 **`40/40=100%`**; FRR **`0,00%`**; RAM pico **`3,74 GB`**; Puro: `10,0%`/`23,3%`/`100%` alucinação/`52,5%` | `validado` (Portão 7 confirmado; derivação determinística em C1 e gate OOD em C2 declarados) |
| Throughput `VerbatimBlockStore` 256 KB (SSD) | blocos contíguos ≥256 KiB, CRC32/SHA-256, LRU 8 MB vs slots 4 KB `Random4K` | `EXP-003`: `6,86 MB` vs `102,4 MB` (`14,9×`), escrita `3,1 ms` vs `469,8 ms` (`151×`), leitura `189–196k q/s` vs `144–145k q/s` (`1,31–1,35×`); p95 `0,0091 ms`, RSS `70,4 MB` | `validado` (Portão 4) |
| Alucinação silenciosa OOD / acurácia efetiva | `Axia-Seed` (Q16 v4 + ⊢ + `Verbatim-Δ` + Juiz) vs Monolito e Neural-Solo | `EXP-004`: **`0,00%`** OOD (0/200) vs `100,0%`/`49,5%`; acurácia efetiva `799/800=99,875%`; System2 economy `719/800=89,875%` | `validado` (Portão 5) |

---

## 9. Governança Científica (Regras Invioláveis)

1. **Zero perda de histórico:** nunca sobrescrever ou apagar resultados anteriores; novas rodadas usam `run_02/`, `run_03/`, ... ou novo ID `EXP-XXX`.
2. **Resultados negativos são ouro:** divergências, colapsos de gradiente ou derrotas para baselines clássicos são registrados com o mesmo detalhe e diagnóstico causal.
3. **Reprodutibilidade completa:** todo `.json` grava `git_commit`, `timestamp`, `seeds`, `hardware`, `versoes_bibliotecas`, `hiperparametros` e `tempo_execucao_segundos`; integridade dos resultados anteriores é verificada por snapshot/SHA-256 antes e depois.
4. **Teoria antes de código; hipótese antes da seed:** toda rodada tem Adendo teórico + `hipotese*.md` com critérios falsificáveis; vereditos honestos em `conclusao*.md`.
5. **Auditoria de bits reais:** nunca esconder custo de biases, escalas, expoentes, tabelas ou empacotamento.
6. **Inferência dura obrigatória:** a métrica oficial é sempre o operador discreto real, com *gap* soft vs. hard.
7. **Commits semânticos e atômicos:** `docs(theory)`, `feat(exp-XXX)`, `result(exp-XXX)`, `docs(log)`, etc.; artefatos pausados/não validados não entram em commits de resultados.
8. **Imutabilidade física:** limites absolutos do Manifesto (Shannon, Fano, casa dos pombos, Landauer, precisão finita) não são "otimizáveis"; só abstrações ruins são alvo.

---

## 10. Fronteira Absoluta vs. Alavancas de Engenharia (síntese do Manifesto)

| Limite absoluto | Implicação para a Axia |
| --- | --- |
| Entropia de Shannon | $\log_2 3 \approx1,585$ bits/peso limita a capacidade bruta; ganhos vêm de *inductive bias* geométrico. |
| Desigualdade de Fano | erro não cai abaixo da incerteza intrínseca dos dados. |
| Casa dos pombos | compressão de hierarquias em baixa dimensão só é possível pela estrutura de baixo grau de liberdade métrica. |
| Landauer / *memory wall* | atacar tráfego de memória (bits/peso + zero recomputação) é mais próximo do limite termodinâmico que reduzir FLOPs nominais. |
| Precisão finita | a bola de Poincaré em FP32 sofre perda perto da borda; `Q16.16` e controle de $c$ são requisitos físicos. |

| Abstração atacada | Substituto Axia |
| --- | --- |
| $\mathbb{R}^d$ plano | $\mathbb{B}_c^d$ hiperbólico com tipos nativos (`PoincareBall`) |
| GEMM denso FP16/FP32 | `TritMat` + `@no_mul` + bit-shifts/CSD + `IsoCSD-16` |
| computação síncrona densa | Cálculo $\Delta\Phi$ (`@zero_delta`, parada adaptativa, `CoordFreeze`) |
| profundidade estática | atrator contrativo com profundidade adaptativa e certificado de Banach |
| Python + kernels C++/CUDA | linguagem `.ax` com complexidade progressiva, ABI custo-zero e alvos `@qpu`/`@fotonico` |

---

## 11. Roteiro para a Especificação Formal v1.0

A passagem deste documento mestre (v1.0 consolidado) para a especificação formal congelada (gramática executável + verificador de tipos + compilador de referência) depende de:

1. **Fechar os portões abertos de H2 e consolidar o sistema:** estado consolidado após as Sessões #11–#15: o **Portão 3 está confirmado e reforçado** (`EXP-002c run_04`: kernel v4 `AnisoCSD2-16`, `0` MULs no assembly de 26.245 linhas, `7,18e-5<1e-3` vs PyTorch e `0.0` bit-exato vs `q16_ref_v4`, Adapt+CF `0,4343/0,1087 µs`, `21,49M q/s` em 4T, Zero-Delta `0,3484/0,0441 µs`; `run_05`: busca L1 top-10 AVX2 `0,00767 ms` p50 em 2.600 nós, `9,76×` vs Euc-C+L2; `run_06`: kernel v6 nativo Win32 MT sem GIL com `0` MULs em **34.368 linhas** de assembly, encoding `11,03/21,47/31,28/39,83/41,94M q/s` em 1T/4T/6T/8T/12T (`3,80×` em 12T; regressão de 8T eliminada) e busca top-10 em lote AVX2 `176,2/398,7/599,5/786,2/1.046,7k q/s` (`5,94×` em 12T, `recall@10=1.0`)); o **Portão 2 está confirmado na `run_03`** (`35,038×` bits, `4,40×` zero-shot DAG) mas **refutado na `run_04`** (`34,296×<35×` e `3,61×<4×`); o **Portão 1 está em 2/4** (`run_09`: **B9 36/36** e **C9 3/3** confirmados; `A9/D9` refutados); o **Portão 4 está confirmado** (`EXP-003`); o **Portão 5 está confirmado** (`EXP-004`); o **Portão 6 está confirmado** (`EXP-005 Axia-LM`: N1–N4 100%, N5 utilidade 96% / FRR 0%, bypass 89,09%, RAM 3,07 GB); o **Portão 7 está confirmado** (`EXP-006 Axia-LM v2`: C1 `40/40=100%`, C2 reais `28/30=93,3%`, armadilhas `10/10` com `0%` de alucinação, C3 `40/40=100%`, FRR `0,00%`, RAM pico `3,74 GB`); e **`Axia v0.1` é executável** em `axia_lang/` (gramática bilíngue congelada, 4 erros estáticos, CLI `check`/`ast`/`run`/`chat`). Próximos passos: fechar A9/D9 com leitura radial por profundidade + rebalanceamento de `λ_anc`/`λ_rad_anc`; recuperar `>35×`/`>4×` no Portão 2; ampliar `Axia-LM v2` para múltiplos seeds/modelos dentro de 6 GB e reduzir a latência de C2 (`~8,4 s`); consolidar o lowering do compilador `Axia v0.1` para as DLLs nativas e validar a gramática congelada em programas externos.
2. **Validar a gramática bilíngue** com parser de referência (PT/EN → mesma AST), verificação estática de `@no_mul`, `@zero_delta`, `@banach`, `@quant` e `@epistemic`.
3. **Implementar `Axia-Net` e `Coletivo`** como bibliotecas sobre os operadores H2 validados, com contratos de bits/ops/incerteza.
4. **Prototipar `Portal` (DBSP → GPU/HTML-WASM)** e **`ZK-Mesh`** (provas de execução) em escala de laboratório.
5. **Definir a semântica de `@qpu` e `@fotonico`** e a contabilidade energética por operação (Landauer) no relatório de compilação.

Enquanto esses passos não forem concluídos, a sintaxe e o sistema de tipos permanecem em rascunho arquitetural evolutivo — como registrado desde a visão geral v0.1.

---

## 12. Referências Internas

- `docs/manifesto.md` — princípios e fronteira absoluta vs. engenharia.
- `docs/constantes_invariantes.md` — tabela viva de constantes e invariantes empíricos.
- `docs/diario_pesquisa.md` — log cronológico imutável (Sessões #0 a #15).
- `docs/teoria/01_camada_tropical_ternaria_hiperbolica.md` — formalização de `EXP-001`.
- `docs/teoria/02_atrator_hiperbolico_ternario_delta.md` — formalização de `EXP-002` (v1.0 + Adendos v2–v9).
- `docs/teoria/03_memoria_verbatim_delta_dbsp.md` — formalização de `EXP-003` (`Verbatim-Δ`, Portão 4).
- `docs/teoria/04_ciclo_fechado_delta_phi_verificacao.md` — formalização de `EXP-004` (`Axia-Seed`, Portão 5).
- `docs/teoria/05_acoplamento_axia_llm_local.md` — formalização de `EXP-005` (`Axia-LM`, Portão 6).
- `docs/linguagem/01_especificacao_formal_axia_v01.md` — especificação executável da linguagem `Axia v0.1` (gramática EBNF, tipos com proveniência, primitivas nativas, 3 programas `.ax`).
- `docs/linguagem/00_visao_geral_axia.md` — rascunho histórico v0.1 (preservado; aponta para este documento).
- `experimentos/EXP-001-tropical-ternario-hiperbolico/` — resultados `run_01`, `run_02`.
- `experimentos/EXP-002-atrator-hiperbolico-laco/` — `hipotese*.md`, `conclusao*.md`, `resultados/run_01..run_09`.
- `experimentos/EXP-002b-mundo-real-ast-dag/` — `hipotese*.md`, `conclusao*.md`, `resultados/run_01..run_04`.
- `experimentos/EXP-002c-microkernel-nativo/` — `hipotese*.md`, `conclusao*.md`, `resultados/run_01..run_06`, fontes C/Q16 (v6 + v5 + v4 + v3 + legado v7).
- `experimentos/EXP-003-memoria-verbatim-delta/` — `hipotese.md`, `conclusao.md`, `resultados/run_01`, fontes `Verbatim-Δ`.
- `experimentos/EXP-004-verificacao-delta-phi/` — `hipotese.md`, `conclusao.md`, `resultados/run_01`, fontes `Axia-Seed`.
- `experimentos/EXP-005-axia-lm-linguagem-natural/` — `hipotese.md`, `conclusao.md`, `resultados/run_01`, fontes `Axia-LM`, exemplo `.ax`.
- `experimentos/EXP-006-raciocinio-composto-e-chat/` — `hipotese.md`, `conclusao.md`, `resultados/run_01` (JSON, 2 CSVs, 3 PNGs), fontes `Axia-LM v2` (C1/C2/C3) e CLI `axia chat`.
- `axia_lang/` — compilador, verificador estático, runtime executável `Axia v0.1`, exemplos `.ax` e CLI `python -m axia_lang` (`check`, `ast`, `run`, `chat`); `scripts/run_all_tests.py` — runner único de testes da raiz.
- `experimentos/EXP-002c-microkernel-nativo/exemplos/cortex_top10_l1.ax` e `experimentos/EXP-003-memoria-verbatim-delta/exemplos/memoria_bitemporal.ax` — exemplos `.ax` completos.
- `docs/relatorio_auditoria_completa_axia.md` — dossiê executivo dos Portões 1–7.
