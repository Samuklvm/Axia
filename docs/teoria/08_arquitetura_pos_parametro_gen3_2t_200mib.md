# Axia Geração 3 — Arquitetura Pós-Parâmetro `2T` em `200 MiB` (Cálculo ΔΦ, 0-MUL)

> **Status epistemológico:** documento de arquitetura formal e auditoria Red-Team. A fatoração de escala `27.248×` (`0,000587 bpw` efetivos para a classe `2T` em `200 MiB` fixos) é uma **projeção analítica** ancorada em duas medidas independentes: síntese algorítmica offline (`358,10×`) e paginação cognitiva local (`76,09×`). Os experimentos `EXP-013`, `EXP-014` e `EXP-015` medem em silício local AVX2 (0 MUL) as quatro primitivas que sustentam essa arquitetura — `QCM-Morph`, `SFO-J3`, `DEMS-TRS` e `BT-Morse-VCM` — sem alegar que um modelo `2T` completo já foi treinado localmente.

---

## 1. Tese: sair do paradigma dos parâmetros densos

Um modelo denso de classe `2T` (`2 × 10¹²` parâmetros) em precisão FP16 ocuparia

$$M_{\mathrm{denso}} = 2\times 10^{12}\times 16\ \text{bits} = 4\ \text{TB} = 32\ \text{Tbits},$$

e mesmo em 4 bits exigiria `1 TB`. A Geração 3 da Axia substitui o armazenamento denso de pesos por **estrutura algébrica + morfogênese + paginação cognitiva**: o conhecimento é sintetizado fora de linha como uma descrição algorítmica curta (Embrião + Cache Quente) e reconstruído sob demanda no Runtime com paginação em blocos contíguos de `256 KiB`.

### 1.1 Fatoração multiplicativa da compressão efetiva

Definimos a taxa efetiva em bits por peso equivalente (`bpw`) para a classe `2T` como

$$\mathrm{bpw}_{\mathrm{ef}} = \frac{16}{\Gamma_{\mathrm{síntese}}\times \Gamma_{\mathrm{paginação}}}.$$

As duas medidas de referência são:

| Fator | Mecanismo | Medida | Ganho |
| --- | --- | --- | ---: |
| $\Gamma_{\mathrm{síntese}}$ | Síntese Algorítmica Gen-3 | `0,04468 bpw` offline; `26,3B` parâmetros equivalentes em `140 MiB` | $16 / 0{,}04468 = \mathbf{358{,}10\times}$ |
| $\Gamma_{\mathrm{paginação}}$ | Paginação Cognitiva | `10,40 GiB` de substrato latente em NVMe → `140 MiB` de RAM ativa; stall $\le 0{,}44\%$ | $10{,}40\times 1024 / 140 = \mathbf{76{,}09\times}$ |
| **Produto** | Arquitetura pós-parâmetro `2T` | $358{,}10 \times 76{,}09$ | $\mathbf{27.248\times}$ |

Portanto,

$$\Gamma = 358{,}10 \times 76{,}09 = 27.247{,}83 \approx \mathbf{27.248\times}, \qquad
\mathrm{bpw}_{\mathrm{ef}} = \frac{16}{27.248} = 0{,}000587\ \text{bpw}.$$

### 1.2 Contabilidade exata do envelope fixo de `200 MiB`

O orçamento de memória da Aria Studio Gen-3 é fixo em `200 MiB` (`209.715.200 B`), independente do tamanho da classe:

| Componente | Tamanho | Função |
| --- | ---: | --- |
| **Embrião** (`QCM-Morph` + `SFO-J3`) | `44 MiB` | Semente quasicristalina comprimida + geometria de incidência Singer/Fano; define a estrutura algébrica sem pesos densos |
| **Cache Quente** | `96 MiB` | Páginas de `256 KiB` do substrato `10,40 GiB` mantidas residentes; 384 páginas em `96 MiB` |
| **Runtime / KV / L2-Morph** | `60 MiB` | Estado de execução, cache KV quantizado `q8_0`, tabelas LUT/morfogenéticas L2 e buffers AVX2 |
| **Total** | **`200 MiB`** | $44 + 96 + 60 = 200\ \text{MiB}$ |

O substrato latente completo ocupa `10,40 GiB` em NVMe (`10,40 GiB / 140 MiB = 76,09×` acima do conjunto ativo Embrião + Cache Quente); a taxa de stall medida na paginação local por blocos contíguos de `256 KiB` é $\le 0{,}44\%$. A memória residente total do app permanece dentro de `200 MiB` fixos para a arquitetura, enquanto o LLM local opcional (driver `llama-server`, `-t 6`, `np=1`, KV `q8_0`) é contabilizado à parte e pode dormir em Modo Soneca.

> **Honestidade de escala:** `27.248×` é o produto das duas taxas medidas em regimes distintos (síntese offline e paginação local). A validade em um modelo `2T` completo depende de as quatro primitivas Gen-3 escalarem sem perda de posto, colapso de Morse ou violação de holonomia — exatamente o que os testes Red-Team e os experimentos `EXP-013..015` auditam nas primitivas.

---

## 2. As quatro primitivas Gen-3 (`MUL = 0`)

Toda a inferência Gen-3 é expressa em aritmética inteira/bitwise. Nenhuma primitiva usa `imul`, `mul`, `pmul*`, `vpmul*` ou `vfmadd*`: a multiplicação é substituída por somas deslocadas (`<<`, `>>`), `XOR`, `AND`, `popcnt`, `tzcnt`, `vpsignd` e tabelas LUT.

### 2.1 `QCM-Morph` — Quasicristal Ammann-Beenker + Morfogênese EP-Δ `Q4.12`

- **Representação do quasicristal:** janela de projeção Ammann-Beenker 2D (simetria octogonal, reticulado $\mathbb{Z}[\zeta_8]$) armazenada em **`32 B`** em ponto fixo **Q0.32** (4 palavras de 64 bits). A projeção usa apenas rotações inteiras por permutação de bits e somas: `MUL = 0`.
- **Morfogênese EP-Δ (`Q4.12`):** campo de densidade $\rho\in\mathbb{Q}_{4.12}$ evolui por

$$\rho^{(t+1)} = \operatorname{clip}_{Q4.12}\!\left(\rho^{(t)} + \eta_{\Delta}\left(\sum_{j\in\mathcal{N}(i)} w_{ij}\,(\rho_j^{(t)}-\rho_i^{(t)}) + S_i\right)\right),$$

onde $\eta_{\Delta}$ e $w_{ij}$ são potências de dois (deslocamentos aritméticos `>>`), $S_i$ é a semente do Embrião e o operador de clipping satura em `[-8, +7,9998]` sem overflow.
- **Critério de posto cheio:** a matriz de resposta morfogenética $A_{\mathrm{morph}}\in\mathbb{Z}^{128\times128}$ deve ter posto **`128/128`** sobre $\mathbb{Q}$ (verificado por eliminação inteira exata com `0` MUL).
- **Critério de queda de MSE:** o erro de reconstrução cai **$\ge 90\%$** em **$\le 8\text{–}16$ passos** quando comparado ao estado inicial do Embrião.
- **Red-Team de ruído:** injeção de ruído aditivo em `5%`, `20%` e `40%` dos coeficientes; o portão de relação sinal-ruído (SNR) rejeita hipóteses abaixo do limiar calibrável e mede a taxa de recuperação e de abstenção.

### 2.2 `SFO-J3` — Incidência Cíclica de Singer $PG(2,2^m)$ + Fano/Coxeter + $J_3(\mathbb{O})$

- **Incidência de Singer:** para $m=1,\dots,5$, o plano projetivo $PG(2,2^m)$ tem $v=q^2+q+1$ pontos e retas ($q=2^m$), com matriz de incidência cíclica $A$ satisfazendo exatamente

$$A^\top A = qI + J, \qquad A A^\top = qI + J,$$

onde $I$ é a identidade e $J$ é a matriz de uns. Para $m=5$ (`PG(2,32)`), $v=1057$; a matriz cíclica é representada por um **diferença-set** de tamanho $q+1=33$ em `1057` bits, ocupando **`45,4 B`** (`363 bits` efetivos), equivalente a **`0,000325 bpw`** na contabilidade do Embrião. A verificação $A^\top A = qI + J$ é exata em inteiros (latência em nanossegundos, sem multiplicação).
- **Plano de Fano (`64 B`):** realização de $PG(2,2)$ em `64 B`, usada como bloco elementar de incidência e como código de paridade.
- **240 Unidades de Coxeter:** o grupo de simetria do reticulado $E_8$ tem `240` raízes; a enumeração por câmaras de Coxeter usa permutações e somas em Q16 (`0` MUL).
- **Separação de 5/5 árvores de Catalan:** as `5` árvores binárias planas com `4` arestas (números de Catalan $C_3 = 5$) são separadas por incidência/estrutura **sem positional embeddings**, demonstrando que a ordem é codificada algebraicamente pelas relações de incidência.
- **Identidade de Jordan em $J_3(\mathbb{O})$:** o espaço das matrizes Hermitianas $3\times3$ sobre os octônios $\mathbb{O}$, com produto de Jordan $X\circ Y = \tfrac12(XY+YX)$, satisfaz

$$(X^2\circ Y)\circ X = X^2\circ(Y\circ X) \quad \forall X,Y\in J_3(\mathbb{O}),$$

verificada em bases inteiras Q16 com `0` MUL (multiplicações por $\tfrac12$ implementadas como `>> 1`).

### 2.3 `DEMS-TRS` — Memória Associativa Densa $2^\Delta$ + Sobol Determinístico + Redutor BCKW/TRS

- **Memória Associativa Densa:** endereçamento por hipercubo binário de dimensão $\Delta$ com ativação `XNOR + popcnt + bit-shift`: a similaridade entre chave $x\in\{0,1\}^N$ e protótipo $p_m$ é

$$s(x,p_m) = \operatorname{popcnt}\bigl(\neg(x\oplus p_m)\bigr) = N - \operatorname{popcnt}(x\oplus p_m),$$

e o recall usa limiar deslocado (`>>`). Para $N=64$ bits e $M=16.384$ padrões (`128 KiB`), exige-se **recall $\ge 99{,}5\%$ com `10%` de ruído** e latência de balde de `1.024` chaves de 256 bits **$\le 2\ \mu s$**.
- **Bit-Streams Determinísticos de Sobol 2D/3D:** sequências $(t,s)$-sobol com matrizes de direção inteiras para $s\in\{2,3\}$ e $L\in\{32,64,128,256,512\}$ amostras; `256` pistas processadas em um único registrador YMM (`8` lanes de 32 bits por pista). A construção usa apenas `XOR` e shifts; no experimento `EXP-014` (`run_01`, função suave 3D $f(x_0,x_1,x_2)=x_0+x_1^2+x_2^3$ com rotações digitais de Cranley-Patterson), o ganho medido contra PRNG de mesma taxa foi de **`18,43×`** em $L=256$ (`6,85×` em $L=32$ até `32,07×` em $L=512$) com **RMSE $0{,}001925$ em $L=256$** ($\le 0{,}011$); o ganho depende da regularidade da função integrada.
- **Redutor BCKW/TRS determinístico:** sistema de reescrita combinatória de base `B, C, K, W` com estratégia normalizadora convergente; cada passo é uma permutação/duplicação estrutural (`0` MUL).
- **Auto-especulação:** o controlador dispara a profundidade `Baixo` como especulação e, quando o auditor Sheaf/TRS detecta incerteza, escala para `Alto`/`Máximo`; em `EXP-014` (`run_01`), 1.000 consultas estratificadas resultaram em erro de decisão **`0,00%`**, taxa de escalonamento `16,8%` e ganho combinado de velocidade (trabalho útil / tempo total) de **`1,712×`** (`2.000 → 1.168` passadas).

### 2.4 `BT-Morse-VCM` — Árvore Ultramétrica de Bruhat-Tits $\mathcal{T}_2$ + Morse de Forman + Fibrado $B_8$

- **Bruhat-Tits $\mathcal{T}_2$:** cada chave de 64 bits é um vértice da árvore binária infinita; a distância ultramétrica é

$$d_2(x,y) = 2^{-v_2(x\oplus y)}, \qquad v_2(z) = \operatorname{tzcnt}(z),$$

com `XOR + tzcnt` (0 MUL). Quatro vistas independentes em $\mathbb{Q}_2^4$ verificam a **desigualdade ultramétrica forte**

$$d_2(x,z) \le \max\{d_2(x,y), d_2(y,z)\} \quad \forall x,y,z,$$

com **`0` violações** e latência em nanossegundos.
- **Colapso de Morse Discreto de Forman:** sobre o complexo $2$-toroidal $T^2$ com `2.400` simplexos (vértices, arestas e faces), um campo vetorial discreto de Forman acopla pares críticos e elimina os demais, produzindo exatamente `4` células críticas com números de Betti

$$\beta_0=1,\quad \beta_1=2,\quad \beta_2=1,\quad \chi=\beta_0-\beta_1+\beta_2=0,$$

e redução de **`600×`** (`2400 → 4`) no complexo homotopicamente equivalente.

- **Fibrado Principal Discreto $B_8$:** cada aresta carrega um elemento do grupo de octônios unitários/discreto $B_8$ em `4 B` (total `128 B` para o grafo de auditoria). A holonomia de cada ciclo é o produto ordenado das arestas; em `100/100` ciclos consistentes a curvatura é **`0`**; ao injetar `100` contradições lógicas não-abelianas, a holonomia detecta **`100%`** dos casos (grafo de auditoria com 8 vértices, 32 arestas de `4 B` = `128 B`).
- **Paginação real:** benchmark em `EXP-015` (`run_01`) com `600` leituras de blocos contíguos de `256 KiB` sobre arquivo temporário de `32 MiB` no SSD local (removido ao final): p50 **`0,028 ms`**, p95 **`0,062 ms`**, p99 **`0,071 ms`** e stall `0,0%` acima de `1,0 ms` (contrato $\le 0{,}44\%$).
- **Controlador de 6 níveis:** simulação em `EXP-015` sobre `1.000` consultas estratificadas: distribuição `L0=4, L1=352, L2=376, L3=43, L4=97, L5=128`, **`0` violações de monotonicidade** e **`0` violações de segurança** (225 consultas de risco crítico corretamente elevadas a $\ge L_4$), média de `1,528` passadas LLM.

---

## 3. Lei formal dos 6 Níveis Nativos de Profundidade de Pensamento

A Aria Studio opera com seis níveis nativos. Seja $q$ a consulta, $c(q)\in\mathbb{N}$ a complexidade lexical, $h(q)\in[0,100]$ o escore Sheaf-$\vdash$ (inverso da helicidade residual H1), $r(q)\in[0,1]$ o risco de injeção/contradição e $f(q)\in\{0,1\}$ a cobertura por fatos trusted. O controlador `Padrão` escolhe o nível $\ell^\star\in\{L_0,\dots,L_5\}$ por

$$\ell^\star(q) = \arg\min_{\ell\in\{0,\dots,5\}} \Bigl\{ \tau(\ell) \;\Bigm|\; \operatorname{Cap}(\ell) \succeq \operatorname{Req}(q) \Bigr\},$$

onde $\tau(\ell)$ é o custo esperado (passadas LLM + ferramentas + verificação) e $\operatorname{Cap}(\ell)$ é a capacidade contratual do nível. A tabela seguinte fixa a lei operacional implementada em `.ax`:

| Nível | Nome | Passadas LLM | Contexto / ferramentas | Verificação | Gatilho típico |
| --- | --- | ---: | --- | --- | --- |
| $L_0$ | **Padrão** | auto | herda do nível resolvido | herda | `padrao` (auto-adaptativo) |
| $L_1$ | **Baixo** | `1` | curto (`max_tokens=220`) | nenhuma extra | saudação, confirmação, pergunta factual curta |
| $L_2$ | **Médio** | `1` | Verbatim-Δ ampliado (`max_tokens=420`) | TaintGuard + Sheaf-$\vdash$ | pergunta técnica simples, definição |
| $L_3$ | **Alto** | `2` | retrieval real de código + plano (`max_tokens=650`) | verificação determinística | arquitetura, código do repo, comparação |
| $L_4$ | **Extremamente Alto** | `2` | rascunho → auditoria Sheaf-$\vdash$/DBSP → refinamento (`max_tokens=950`); múltiplas consultas web | citações rigorosas + auditoria | pesquisa profunda, análise multi-fonte |
| $L_5$ | **Máximo** | `4` | decomposição + rascunho + auditoria + crítica + reparo (`max_tokens=950`); web + código completos | verificação completa + `Sheaf-⊢` + holonomia $B_8$ | fronteira, verificação total, risco alto |

A lei de monotonicidade exigida do controlador é

$$\operatorname{Req}(q_1)\preceq \operatorname{Req}(q_2) \implies \ell^\star(q_1)\le \ell^\star(q_2),$$

e a lei de segurança: se $r(q) > \rho_{\mathrm{crit}}$ ou $h(q) < h_{\min}$, então $\ell^\star(q)\ge L_4$ e a auditoria de holonomia $B_8$ é obrigatória. O nível `Padrão` nunca “inventa” passadas: com o LLM desligado, os passos LLM aparecem como `desligado` na linha do tempo e o fallback é determinístico.

---

## 4. Auditoria Red-Team e critérios de falsificação

| Vetor de ataque / falha | Primitiva testada | Critério de aprovação | Critério de falsificação |
| --- | --- | --- | --- |
| Ruído aditivo `5% / 20% / 40%` no Embrião | `QCM-Morph` | MSE cai `100%` em `2` passos (alvo $\ge 90\%$ em $\le 16$), red-team 5/20/40% com SNR 16,9/9,8/7,0 dB aprovado | MSE não cai ou posto $<128/128$ |
| Contradição de incidência / paridade | `SFO-J3` | $A^\top A = qI+J$ exato e separação `5/5` Catalan sem posição | qualquer erro de incidência ou colapso de separação |
| Identidade de Jordan não associativa | `SFO-J3` ($J_3(\mathbb{O})$) | resíduo inteiro `0` em Q16 | resíduo diferente de zero |
| Ruído `10%` em `M=16.384` padrões | `DEMS-TRS` | recall $\ge 99{,}5\%$; balde `1.024×256b` $\le 2\ \mu s$ | recall menor ou latência acima |
| Sequência de baixa discrepância vs PRNG | `DEMS-TRS` (Sobol) | ganho `18,43×` vs PRNG e RMSE `0,001925` em $L=256$ (alvo $\le 0{,}011$) | ganho nulo ou RMSE acima |
| Contradição lógica não-abeliana | `BT-Morse-VCM` ($B_8$) | holonomia `0/100` ciclos consistentes e `100%` detecção na injeção | falso negativo ou falso positivo |
| Violação ultramétrica | `BT-Morse-VCM` ($\mathcal{T}_2$) | `0` violações em $d_2(x,z)\le\max\{d_2(x,y),d_2(y,z)\}$ | qualquer violação |
| Colapso topológico incorreto | `BT-Morse-VCM` (Morse) | `4` células críticas, $\beta=(1,2,1)$, $\chi=0$, redução `600×` | Betti ou contagem divergente |
| Multiplicação escondida no kernel | Todos os `.s` AVX2 | `mul_instructions_total == 0` no disassembly | qualquer `imul/mul/vpmul*/vfmadd*` |
| Alucinação de escala | Arquitetura `2T` | separar projeção analítica de medição local; `27.248×` rotulado como projeção | apresentar `27.248×` como medição de modelo treinado |

### 4.1 Limites de validade

1. O produto `27.248×` combina medidas de regimes diferentes; não substitui um treinamento `2T` completo.
2. Os experimentos `EXP-013..015` validam as primitivas isoladas em CPU Ryzen 5 5600GT (AVX2, 6/12 threads), não a latência de um modelo de 2 trilhões de parâmetros em produção.
3. A paginação em `256 KiB` foi medida em SSD local com arquivo temporário; o comportamento sob pressão de memória real do sistema operacional pode variar.
4. A holonomia $B_8$ detecta contradições no grafo auditado; a completude lógica para sistemas arbitrários permanece indecidível em geral.
5. O `0-MUL` vale para os kernels de inferência/auditoria; Python/host e `llama-server` (opcional) não fazem parte da alegação `MUL=0`.

---

## 5. Integração na Aria Studio

- `aria/core/registro.ax` pluga `codec=ghp_banach_v1`, `reasoner=llama_server_lazy` e os novos módulos Gen-3 no registro modular de 5 slots: `qcm_morph_v1`, `dems_trs_v1`, `bt_morse_vcm_v1` e o auditor de holonomia `b8_holonomy_guard`.
- O controlador automático `Padrão` combina `resolver_nivel_auto` (complexidade + Sheaf-$\vdash$) com os sinais Gen-3 (posto/morfogênese, recuperação densa e holonomia $B_8$) para escolher entre os 6 níveis nativos.
- A UI `.ax` exibe as etapas reais na linha do tempo e mantém a telemetria silenciosa fora de perguntas técnicas explícitas.

---

## 6. Referências internas

- `docs/teoria/06_codecs_cognitivos_geracao_1_2.md`
- `docs/teoria/07_*` (codecs Gen-2/3)
- `experimentos/EXP-013-qcm-morph-e-sfo-j3/`
- `experimentos/EXP-014-dems-trs-hopfield-sobol/`
- `experimentos/EXP-015-bt-morse-vcm-e-6-niveis/`
- `docs/relatorio_auditoria_completa_axia.md`
- `docs/diario_pesquisa.md`
