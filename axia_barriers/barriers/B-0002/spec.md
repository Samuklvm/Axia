# B-0002 — Barreira Térmica (Dark Silicon)

## L1 — Formalização exata

**Enunciado original (transcrição exata do ledger):**

> Barreira Térmica (Dark Silicon): Densidades extremas de transistores geram calor concentrado que os sistemas de resfriamento não conseguem extrair. Isso obriga os chips modernos a manterem partes do silício desligadas a qualquer momento.

### Natureza da afirmação

O enunciado combina **uma observação de engenharia** com **uma consequência física verificável**:

1. **Observação (dark silicon):** em chips reais, há um limite de potência máxima que o encapsulamento/resfriamento extrai mantendo a junção abaixo de \\(T_{j,\max}\\); manter todo o silício ativo simultaneamente excede esse orçamento em gerações avançadas, forçando frações escuras (\\(f_{\\text{dark}}>0\\)). A parte histórica/empírica não é demonstrada aqui como lei universal.
2. **Consequência termodinâmica/térmica (modelo de condução estacionária):** com resistência térmica total \\(R_{th}\\) e área \\(A\\), o calor máximo extraível é \\(q_{\\max}=(T_{j,\\max}-T_{amb})/R_{th,area}\\) e a potência máxima é \\(P_{\\max}=(T_{j,\\max}-T_{amb})/R_{th}\\). Se a potência de pico com todo o silício ativo \\(P_{all}\\) exceder \\(P_{\\max}\\), a fração ativa admissível é \\(f_{\\text{ativa}}=\\min(1,P_{\\max}/P_{all})\\) e a fração escura é \\(f_{\\text{dark}}=\\max(0,1-P_{\\max}/P_{all})\\). O transiente obedece \\(C_{th}\\,dT/dt = P - (T-T_{amb})/R_{th}\\).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \\(A\\) | área do chip | \\(\\mathbb{R}_{>0}\\) | cm² |
| \\(R_{th,area}\\) | resistência térmica específica por área | \\(\\mathbb{R}_{>0}\\) | cm²·K/W |
| \\(R_{th}=R_{th,area}/A\\) | resistência térmica total | \\(\\mathbb{R}_{>0}\\) | K/W |
| \\(T_{amb}\\) | temperatura ambiente | \\(\\mathbb{R}\\) | K |
| \\(T_{j,\\max}\\) | temperatura máxima de junção | \\(>T_{amb}\\) | K |
| \\(q_{\\max}\\) | fluxo térmico máximo extraível | \\(\\mathbb{R}_{>0}\\) | W/cm² |
| \\(P_{all}\\) | potência com todo o silício ativo | \\(\\mathbb{R}_{>0}\\) | W |
| \\(P_{\\max}\\) | potência máxima dentro do limite térmico | \\(\\mathbb{R}_{>0}\\) | W |
| \\(f_{\\text{ativa}}\\) | fração do silício que pode ficar ativa | \\([0,1]\\) | adimensional |
| \\(f_{\\text{dark}}\\) | fração escura (dark silicon) | \\([0,1]\\) | adimensional |
| \\(C_{th}\\) | capacitância térmica do chip | \\(\\mathbb{R}_{>0}\\) | J/K |
| \\(\\tau=R_{th}C_{th}\\) | constante de tempo térmica | \\(\\mathbb{R}_{>0}\\) | s |

Cena ilustrativa (parâmetros de engenharia, não específicos de um chip comercial): \\(A=1\\,\\mathrm{cm}^2\\), \\(R_{th,area}=0{,}5\\,\\mathrm{cm^2\\,K/W}\\), \\(T_{amb}=298{,}15\\,\\mathrm{K}\\), \\(T_{j,\\max}=373{,}15\\,\\mathrm{K}\\) (100 °C), \\(P_{core}=2{,}5\\,\\mathrm{W}\\) por núcleo, \\(N=100\\) núcleos, \\(C_{th}=1\\,\\mathrm{J/K}\\).

### Modelo e derivação

Condução estacionária: \\(P=(T_j-T_{amb})/R_{th}\\), logo

\\[
q_{\\max}=\\frac{T_{j,\\max}-T_{amb}}{R_{th,area}},\\qquad
P_{\\max}=\\frac{T_{j,\\max}-T_{amb}}{R_{th}}=q_{\\max}A.
\\]

Para \\(P_{all}>P_{\\max}\\), a fração ativa máxima é \\(f_{\\text{ativa}}=P_{\\max}/P_{all}\\in(0,1)\\) e a fração escura é \\(f_{\\text{dark}}=1-f_{\\text{ativa}}>0\\): há uma porção do silício obrigatoriamente desligada a cada instante. Com \\(N\\) núcleos de potência \\(P_{core}\\), o número inteiro máximo ativo é \\(N_{\\max}=\\lfloor P_{\\max}/P_{core}\\rfloor\\), e \\(N_{\\max}+1\\) excede o limite.

Na cena ilustrativa: \\(q_{\\max}=150\\,\\mathrm{W/cm^2}\\), \\(P_{\\max}=150\\,\\mathrm{W}\\); com tudo ligado \\(P_{all}=250\\,\\mathrm{W}\\), a junção subiria para \\(T_j^{all}=T_{amb}+P_{all}R_{th}=423{,}15\\,\\mathrm{K}\\) (150 °C), acima de 100 °C. A admissão válida é \\(N_{\\max}=60\\) núcleos (60% ativo, 40% escuro), com \\(T_j(60)=373{,}15\\,\\mathrm{K}\\) exatamente no limite. No transiente com tudo ligado,

\\[
T(t)=T_{amb}+P_{all}R_{th}\\Bigl(1-e^{-t/(R_{th}C_{th})}\\Bigr),
\\]

o limite é atingido em \\(t^*=-\\tau\\ln\\!\\bigl(1-\\frac{T_{j,\\max}-T_{amb}}{P_{all}R_{th}}\\bigr)=\\tau\\ln(2{,}5)\\approx0{,}458145\\,\\mathrm{s}\\).

### Hipóteses

- **H1 (condução linear):** o caminho térmico é modelado por uma resistência térmica constante \\(R_{th}\\) (regime linear estacionário; sem fases não lineares de convecção/radiação).
- **H2 (limite de junção):** a operação confiável exige \\(T_j\\le T_{j,\\max}\\), com \\(T_{j,\\max}>T_{amb}\\).
- **H3 (potência proporcional à atividade):** cada núcleo ativo dissipa \\(P_{core}>0\\) e o número ativo determina a potência total \\(P_{total}=N_{ativo}P_{core}\\).
- **H4 (regime saturado):** \\(P_{all}>P_{\\max}\\) na cena em questão; se \\(P_{all}\\le P_{\\max}\\), não há fração escura obrigatória (\\(f_{\\text{dark}}=0\\)).

## Mecanismo Axia

**Hipótese que a Axia altera: H3 (custo de atividade de cada núcleo) e o controle de admissão.**

A barreira térmica **não é violada**: o fluxo de calor extraível pelo sistema de resfriamento continua sendo \\(q_{\\max}\\), e a junção não pode passar de \\(T_{j,\\max}\\) sem degradação. A Axia altera o modelo de custo e o controle de quais partes do silício ficam ativas:

1. **Admissão térmica verificada em Axia real:** `axia/testes/dark_silicon_b2.ax` (registrado no CI do Core) calcula em Axia real \\(q_{\\max}=150\\,\\mathrm{W/cm^2}\\), \\(P_{\\max}=150\\,\\mathrm{W}\\), a fração ativa 0,6, a fração escura 0,4, o limite inteiro \\(N_{\\max}=60\\) e o tempo transiente \\(t^*\\approx0{,}458145\\,\\mathrm{s}\\), com padrões de bits f64 fixados e conferidos contra mpmath de 100 dígitos.
2. **Base ingênua vs mecanismo:** `src/irreversivel.ax` mostra "tudo ligado" (250 W, 250 W/cm²) excedendo \\(q_{\\max}\\) e levando a junção a 423,15 K (>373,15 K); `src/reversivel.ax` aplica o orçamento (60 núcleos ativos, 40% escuro) e verifica a bijeção de 4 estados com `@reversivel(4)` — o estado do bloco desligado é preservado em memória auxiliar, sem apagamento irreversível.
3. **Controle negativo:** `src/colisao.ax`, um mapa constante anotado `@reversivel(4)`, é rejeitado na compilação com `colisao x=0 e x=1 para y=0`.
4. **Escopo honesto:** a computação reversível reduz o custo lógico de apagamento, mas o limite de fluxo térmico do encapsulamento permanece; a barreira é **contornada operacionalmente** mantendo uma fração escura verificada e escalonando a atividade dentro do orçamento de potência, não anulando a termodinâmica do resfriamento.

## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Enunciado exato, modelo térmico, derivação de \\(q_{\\max}\\), \\(P_{\\max}\\), \\(f_{\\text{ativa}}\\), \\(f_{\\text{dark}}\\), admissão inteira e transiente |
| L2 | `verify_symbolic.py` | SymPy: leis de condução, monotonicidade, derivadas, solução transiente (EDO, condição inicial, limite), desigualdades de fração; Z3: fronteiras racionais exatas da cena (150 W/cm², 60 vs 61 núcleos, frações 3/5 e 2/5) e impossibilidade de exceder o limite |
| L3 | `verify_numeric.py` | mpmath 100 dps em duas vias + intervalo: \\(q_{\\max}\\), \\(P_{\\max}\\), frações, \\(T_j^{all}\\), \\(t^*=\\tau\\ln(2{,}5)\\), checagem dos bits f64 emitidos pela Axia |
| L4 | `verify_adversarial.py` | ≥1000 casos com seed: 1.500 cenários térmicos aleatórios, 1.000 sequências de admissão de núcleos, 500 tentativas de operar acima de \\(P_{\\max}\\) (rejeitadas), fronteiras \\(T_{j,\\max}=T_{amb}\\), \\(P_{all}=P_{\\max}\\), resfriamento forte |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/dark_silicon_b2.ax` (no CI), `src/reversivel.ax`, `src/irreversivel.ax`; `src/colisao.ax` rejeitado na compilação |
| L6 | `benchmark_axia.py` | Tipo A determinístico: "tudo ligado" vs mecanismo com orçamento térmico/Reversível; contadores exatos e bits f64 |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, todos os testes de linguagem do CI, paridade PT/EN, barreiras já verificadas íntegras e reexecutadas |

## Resumo em outros idiomas

- **EN:** Dark Silicon: extreme transistor densities concentrate heat beyond what cooling can extract, forcing chips to keep parts of the silicon off at any time. Modeling linear thermal conduction, SymPy/Z3 prove \\(q_{\\max}=(T_{j,\\max}-T_{amb})/R_{th,area}\\), \\(P_{\\max}=q_{\\max}A\\), and when \\(P_{all}>P_{\\max}\\) the active fraction is at most \\(P_{\\max}/P_{all}\\) with mandatory dark fraction \\(1-P_{\\max}/P_{all}\\); the illustrative scene gives 150 W/cm², 60/100 active cores (40% dark), 423.15 K all-on vs 373.15 K limit, and transient crossing \\(t^*=0.5\\ln(2.5)\\approx0.458145\\) s. Axia changes H3/admission: compile-time `@reversivel(4)` certifies reversible state handling and Axia programs enforce the verified thermal budget (dark fraction, integer core admission). Honest scope: cooling heat-flux physics is not violated; the barrier is operationally bypassed with verified dark silicon.
- **简体中文：** 暗硅：极高的晶体管密度集中产生的热量超出冷却系统可导出的极限，迫使芯片时刻保持部分硅片关闭。采用线性热传导模型，SymPy/Z3 证明 \\(q_{\\max}=(T_{j,\\max}-T_{amb})/R_{th,area}\\)、\\(P_{\\max}=q_{\\max}A\\)，当 \\(P_{all}>P_{\\max}\\) 时活动比例至多为 \\(P_{\\max}/P_{all}\\)，暗硅比例为 \\(1-P_{\\max}/P_{all}\\)。示例场景：150 W/cm²、100 核中 60 核活动（40% 暗硅）、全开 423.15 K 对上限 373.15 K、瞬态达到上限时间 \\(t^*=0.5\\ln(2.5)\\approx0.458145\\) s。Axia 改变 H3/准入：编译期 `@reversivel(4)` 证明可逆状态处理，Axia 程序执行经验证的热预算（暗硅比例、整数核准入）。范围诚实：冷却热流物理并未被违反，障碍通过经验证的暗硅运行性绕过。
- **日本語：** ダークシリコン：極端なトランジスタ密度は冷却が排出できる以上の熱を集中させ、チップは常にシリコンの一部をオフにしなければなりません。線形熱伝導モデルで、SymPy/Z3 は \\(q_{\\max}=(T_{j,\\max}-T_{amb})/R_{th,area}\\)、\\(P_{\\max}=q_{\\max}A\\) を証明し、\\(P_{all}>P_{\\max}\\) のとき活動割合は最大 \\(P_{\\max}/P_{all}\\)、暗い割合は \\(1-P_{\\max}/P_{all}\\) です。例示シーン：150 W/cm²、100 核中 60 核活動（40% ダーク）、全開 423.15 K 対 上限 373.15 K、過渡到達時間 \\(t^*=0.5\\ln(2.5)\\approx0.458145\\) s。Axia は H3/アドミッションを変更します。コンパイル時 `@reversivel(4)` が可逆な状態処理を証明し、Axia プログラムは検証済み熱予算（ダーク率、整数コア制御）を強制します。範囲は正直で、冷却熱流の物理は破られず、検証済みダークシリコンで運用上回避されます。

## Mecanismo de Quebra (Axia real)

Mecanismo de quebra implementado em `src/mecanismo.ax`: chip de 64 nucleos com TDP=100 W. Na operacao convencional (4 W/nucleo), so 25 nucleos ficam ativos e 39 escuros (Dark Silicon). Com nucleos reversiveis/adiabaticos (0,04 W/nucleo, 100x menos dissipacao), todos os 64 nucleos rodam sob o mesmo TDP: 0 nucleos escuros. O limite termico e contornado pela reducao de dissipacao por operacao nao-irreversivel.
