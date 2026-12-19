# Arquitetura Mestra da Linguagem Axia (`.ax`)

- **Versão:** `0.1-blueprint`
- **Data:** 2026-12-17
- **Status:** Documento vivo de arquitetura (guiado por evidência experimental — `EXP-001` validado, `EXP-002` em curso)
- **Núcleo Formal:** Cálculo $\Delta\Phi$ (Fluxo Variacional, Lentes Bidirecionais e Tipos Termodinâmicos)

---

## 1. Tese Central e Princípio de Projeto

A **Axia** não é uma linguagem construída para remendar a pilha clássica (Von Neumann + FP16/FP32 + Virtual DOM + SO monolítico). Ela nasce de um núcleo matemático mínimo capaz de unificar **IA nativa ultraleve**, **Web/UI de altíssimo desempenho**, **jogos 3D/simulações massivas (Nexo Village)** e **sistemas críticos/kernel à prova de erros**.

### Regra de Ouro: Complexidade Progressiva
1. **Simples por fora:** código limpo e legível (em Português ou Inglês sobre a mesma AST canônica), com inferência automática de memória, paralelismo e diferenciação incremental.
2. **Cirúrgica por dentro:** o mesmo arquivo `.ax` permite abrir o capô com anotações formais (`@cirurgico`, `@criativo`, `@orcamento`, `@layout(SoA)`, `@gpu`, `@reversivel`) sem trocar de linguagem.
3. **Respeito rigoroso à física:** limites absolutos (Shannon, Fano, Landauer) são respeitados; limites de engenharia (multiplicação densa `GEMM`, *garbage collection*, *Virtual DOM*, serialização, *Memory Wall*) são eliminados na raiz.

---

## 2. Evidências Empíricas Já Incorporadas

| Experimento | Primitiva / Descoberta | Resultado Medido | Regra Arquitetural Cravada |
| :--- | :--- | :--- | :--- |
| `EXP-001 run_02` | `Hyp-T3-Shift` (Ternário Diádico Hiperbólico) | mAP `0.8864` ($d=32$) vs. `0.8654` (`Euc-FP32 d=64`) com **2,88% dos bits** (`0.707 KB`) e **`MUL = 0`** | Adotada como **Primitiva #1**. Proibido aplicar RMS/LayerNorm que destrua a norma radial no espaço tangente hiperbólico. |
| `EXP-002 run_01` | `Hyp-T3-Loop` (Laço Iso-Memória) | mAP **`0.9690`** ($d=32$, mesmos `0.707 KB`, `MUL = 0`); `0` ops confirmadas em $\Delta x = 0$ (`24/24`) | Profundidade em laço funciona sem RAM extra, mas exige **ponto fixo certificado (Banach)** ou regularização de equilíbrio (`run_02`) para evitar deriva até a borda $\Lambda$. |

---

## 3. Pilha Completa da Axia (Da Camada +4 até a Camada -4)

| Camada | Nome | Papel na Pilha | Mecanismo-Chave |
| :---: | :--- | :--- | :--- |
| **+4** | **Axia Mind (IA Nativa)** | Chat integrado ao compilador, rodando até em notebooks antigos (4–8 GB RAM, sem GPU) | Núcleo especialista `MUL = 0` (<1 GB) + decodificação guiada pela AST/tipos + conhecimento sob demanda (Engram/DBSP) |
| **+3** | **Linguagem Axia (`.ax`)** | Sintaxe bilíngue (`PT` $\leftrightarrow$ `EN`), UI declarativa WebGPU, Jogos 3D, Full-Stack e FFI | AST Canônica endereçada por hash + Álgebra de Clifford ($\mathcal{G}_{3,0,1}$) + pontes C/Rust/Python/WASM |
| **+2** | **Cálculo $\Delta\Phi$ & Compilador** | Provas estáticas de RAM/latência, diferenciação incremental ($\partial_\Delta$) e segurança | Cibernética Categórica (Lentes), Tipos Lineares, IFC (`Segredo`/`NaoConfiavel`), Causalidade (`do-calculus`) |
| **+1** | **Motor Cognitivo & Memória** | Raciocínio de fronteira em poucos KB/MB e **0% de perda de contexto** | `Hyp-T3-Shift` + Atrator de Banach + Equilibrium Propagation ($O(1)$ RAM) + Substrato Reversível DBSP + Estruturas Sucintas |
| **0** | **Módulos de Sistema & Mundo** | Módulos isolados e trocáveis ao vivo (*hot-swap*) para Nexo, Nexo Village e apps críticos | Isolamento por tipo (sem troca de anel), *rollback* instantâneo por delta e Tempo Multiescala Determinístico |
| **-1** | **Sub-Kernel (Nano-Exokernel)** | Fatiamento seguro de silício, barramento zero-copy e relógio `@orcamento` | Poucas dezenas de KB + **Proof-Carrying Code**; roda hoje sobre Win/Linux e futuramente *bare-metal* |
| **-2** | **Firmware, ISA & SmartSSD** | Instruções nativas e filtragem dentro do armazenamento | Extensões RISC-V (`T3_ADDSUB_SHIFT`, `DELTA_SKIP`, CHERI) + circuitos DBSP no controlador NVMe |
| **-3** | **Circuito Digital (RTL)** | Compilação direta Axia $\to$ Verilog / FPGA / ASIC | Elimina busca/decodificação de instruções (Von Neumann); somadores + SRAM com `MUL = 0` |
| **-4** | **Chão da Física** | Computação assíncrona e em memória | Lógica *Clockless* (só comuta quando $\Delta \neq 0$) + *Compute-in-Memory* (Ohm/Kirchhoff) + *p-bits* termodinâmicos |

---

## 4. Os 9 Pilares Profundos do Núcleo $\Delta\Phi$

1. **Cibernética Categórica (Lentes Bidirecionais):** IA (`Hyp-T3-Shift`/atratores), UI incremental, bancos de dados (DBSP) e agentes econômicos do Nexo Village compilam para a mesma representação intermediária (IR) bidirecional (estado para frente, erro/delta/utilidade para trás).
2. **AST Endereçada por Hash + Persistência Ortogonal:** Definições são identificadas pelo hash criptográfico da AST Canônica (fim do *dependency hell* e bilinguismo `PT` $\leftrightarrow$ `EN` 100% blindado). O layout binário na RAM é idêntico ao do SSD (zero serialização JSON/ORM).
3. **Regimes Dinâmicos no Tipo (`@cirurgico` vs. `@criativo`):**
   - `@cirurgico`: trava contração de Banach ($\hat{\lambda} < 0$), exige proveniência verificável e aciona o Portão Epistêmico de Abstenção ($\vdash$) diante de incerteza ou entrada OOD.
   - `@criativo`: explora a borda do caos ($\hat{\lambda} \approx 0$) ou *p-bits* termodinâmicos em *sandbox* isolada; nada dali altera o mundo real sem passar pelo portão `@cirurgico`.
4. **Treino e Inferência Unificados (`Equilibrium Propagation`):** Usa o mesmo circuito `MUL = 0` do atrator para aprender localmente com memória constante $O(1)$, eliminando *backpropagation* global e habilitando aprendizado contínuo em hardware modesto.
5. **Imunidade Matemática a Vazamento e *Prompt Injection* (IFC):** Tipos nativos de sigilo (`Segredo<T>` vs. `Publico<T>`) e confiança (`NaoConfiavel<T>` vs. `Verificado<T>`). O compilador recusa gerar executáveis onde dados secretos vazem ou entradas não confiáveis acionem ferramentas sem verificação formal.
6. **Causalidade Formal Nativa (`do-calculus`):** Distinção tipada entre correlação observacional ($P(Y \mid X)$) e intervenção causal ($\operatorname{do}(X = x)$) no grafo episódico.
7. **0% de Perda de Contexto + Estruturas Sucintas:** Acoplamento do atrator neural a um log/grafo bitemporal reversível (DBSP) e estruturas sucintas que permitem busca e deltas diretamente sobre dados comprimidos.
8. **Proof-Carrying Code no Sub-Kernel:** Módulos auto-otimizados pela IA ou atualizados via *hot-swap* só entram na `Camada -1` acompanhados de certificado compacto de prova de memória, capacidades e latência.
9. **Tempo Multiescala Determinístico:** Domínios de taxa independentes (ex.: áudio 12,5 Hz, tela 120 Hz, física 240 Hz, raciocínio profundo assíncrono) com ordenação causal — zero *stuttering*, replay bit-a-bit e aceleração $1000\times$ em simulações como o Nexo Village.

---

## 5. Os 4 Horizontes de Execução

- **Horizonte 1 (Atual — Fundação Matemática):** Validar `Hyp-T3-Shift` (feito), Atrator de Banach + Portão Anti-Alucinação (`EXP-002 run_02`) e Memória 0% Perda (`EXP-003`).
- **Horizonte 2 (Axia v0.1):** Compilador núcleo $\Delta\Phi$, sintaxe bilíngue `PT`/`EN`, UI WebGPU, FFI (C/Rust/Python/WASM) e protótipo da **Axia Mind**.
- **Horizonte 3 (As 5 Fronteiras):** Compilador Vivo com *Proof-Carrying Code*, Simulação Contrafactual / Viagem no Tempo, Enxame Cognitivo Local, Software Líquido e compilação Axia $\to$ FPGA (`MUL = 0`).
- **Horizonte 4 (Além do Horizonte):** Motor de Descoberta Científica Autônoma, Internet de Deltas (pós-HTTP) e Computação Reversível / *Clockless* / *Compute-in-Memory*.