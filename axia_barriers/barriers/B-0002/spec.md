# B-0002 — Segunda Lei da Termodinâmica (Entropia Física)

## L1 — Formalização exata

**Enunciado original (transcrição exata do ledger):**

> Segunda Lei da Termodinâmica (Entropia Física): Em qualquer sistema fechado, a entropia tende a aumentar. Na computação, o processamento gera calor residual que exige dissipação ativa para evitar a degradação ou destruição do hardware.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | entropia termodinâmica | \(\mathbb{R}\) | J·K⁻¹ |
| \(\Omega\) | número de microestados acessíveis | \(\mathbb{N}_{>0}\) | adimensional |
| \(k_B\) | constante de Boltzmann (SI exato) | \(1{,}380649\times10^{-23}\) | J·K⁻¹ |
| \(T_h, T_c\) | temperaturas das fontes quente e fria | \(\mathbb{R}_{>0}\), \(T_h \ge T_c\) | K |
| \(Q\) | calor transferido | \(\mathbb{R}_{\ge 0}\) | J |
| \(W\) | trabalho extraído por ciclo | \(\mathbb{R}\) | J |
| \(p_i\) | probabilidade do microestado \(i\) | \([0,1]\), \(\sum p_i = 1\) | adimensional |

Análise dimensional: \([Q/T] = \mathrm{J\,K^{-1}} = [S]\), \([k_B \ln \Omega] = \mathrm{J\,K^{-1}}\), \([k_B T] = \mathrm{J} = [W]\).

### Formulações equivalentes usadas nas provas

- **Clausius (entropia):** para um sistema fechado, \(\Delta S_{\text{univ}} = \Delta S_{\text{sist}} + \Delta S_{\text{viz}} \ge 0\), com igualdade no limite reversível.
- **Contagem de Boltzmann:** \(S = k_B \ln \Omega\); em um sistema isolado com \(\Omega\) microestados equiprováveis, a evolução espontânea só pode manter ou aumentar \(\Omega\).
- **Kelvin–Planck:** nenhuma máquina térmica cíclica converte 100% do calor absorvido em trabalho: se \(Q_c = 0\) e \(Q_h > 0\), então \(\Delta S = -Q_h/T_h < 0\).
- **Carnot:** para fontes \(T_h \ge T_c > 0\), \(\eta = W/Q_h \le 1 - T_c/T_h\); a igualdade vale no ciclo reversível, com \(Q_c/Q_h = T_c/T_h\) e \(\Delta S_{\text{univ}} = 0\).
- **Flutuações (Crooks/Jarzynski):** \(P_F(W)/P_R(-W) = e^{\beta(W-\Delta F)} \Rightarrow \langle W\rangle \ge \Delta F\), com igualdade apenas em equilíbrio.

### Hipóteses

- **H1 (sistema fechado):** nenhuma troca de matéria; trocas de energia com reservatórios térmicos ou trabalho são contabilizadas.
- **H2 (estado de equilíbrio local):** cada reservatório está à temperatura \(T\) bem definida e cede/absorve calor reversivelmente, \(\Delta S_{\text{res}} = \pm Q/T\).
- **H3 (evolução determinística reversível):** em um sistema isolado ideal, a dinâmica microscópica é uma bijeção no espaço de fases (Liouville); a entropia de Shannon da distribuição conjunta é invariante.
- **H4 (irreversibilidade macroscópica):** ao apagar/coarse-grain informação (vazamento de calor para o banho, mistura, atrito), o número de microestados acessíveis aumenta e a entropia total cresce.
- **H5 (hardware real):** o calor residual do processamento eleva a temperatura local e exige dissipação ativa; abaixo do limite de Landauer não se pode operar, e acima dele a engenharia térmica é viável (não é objeto de prova física, e sim de contabilidade de entropia).

### Derivação principal

Troca de calor \(Q \ge 0\) de um reservatório quente \(T_h\) para um frio \(T_c \le T_h\):

\[
\Delta S_{\text{univ}} = -\frac{Q}{T_h} + \frac{Q}{T_c} = \frac{Q\,(T_h - T_c)}{T_h T_c} \ge 0,
\]

com igualdade sse \(Q = 0\) ou \(T_h = T_c\). Para \(N\) microestados equiprováveis, a evolução irreversível de \(\Omega_i\) para \(\Omega_f \ge \Omega_i\) produz:

\[
\Delta S = k_B \ln\frac{\Omega_f}{\Omega_i} \ge 0.
\]

A prova completa por SymPy/Z3 está na Camada 2; a numérica de 100 dígitos com intervalo na Camada 3.

## Mecanismo Axia

**Hipótese que a Axia altera: H4 (irreversibilidade do processamento).**

A segunda lei não é violada nem contrariada. A Axia altera o modelo de cômputo para que a hipótese de irreversibilidade deixe de se aplicar onde há memória disponível:

1. **Contagem exata em tempo de compilação:** `@reversivel(N)` avalia a função pura em todos os \(N\) estados e rejeita colisões — qualquer mapa não injetivo (que colapsaria \(\Omega\)) é recusado. O controle negativo `src/demonio.ax`, que tenta colapsar 4 estados em 2, falha na compilação com `colisao x=0 e x=1 para y=0`.
2. **Evolução reversível preserva \(\Omega\):** o mapa \((x,m)\mapsto(m, x\oplus m)\) é bijetivo nos 4 estados, logo \(\Omega_f = \Omega_i\) e \(\Delta S = 0\). Em `axia/testes/segunda_lei.ax` o programa real calcula ainda o ganho de entropia de dois sólidos de Einstein (35 → 330 microestados, \(\Delta S = k_B \ln(330/35)\)) e a produção irreversível de calor (1 J de 600 K para 300 K, \(\Delta S = 1/600\ \mathrm{J/K}\)), confirmando quantitativamente a seta do tempo.
3. **Limite reversível de Carnot:** entre 600 K e 300 K, com \(Q_h = 1\) J, o caminho reversível extrai \(W = 0{,}5\) J e tem \(\Delta S_{\text{univ}} = 0\); o caminho irreversível espontâneo dissipa esses mesmos 0,5 J como exergia destruída. `src/irreversivel.ax` e `src/reversivel.ax` comparam os dois em Axia real.

**Escopo honesto:** processamento real continua gerando calor residual; a segunda lei segue obrigando dissipação ativa no hardware. O que a Axia garante é que a **informação lógica** pode ser manipulada sem produção inevitável de entropia quando o cálculo é reversível e há bits auxiliares para reter o histórico. O calor de Joule/CMOS e o custo de apagar os bits auxiliares permanecem sujeitos à termodinâmica.

## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Enunciado exato, hipóteses H1–H5, dimensionalidade, derivação |
| L2 | `verify_symbolic.py` | SymPy: Clausius, Boltzmann, Carnot, Kelvin–Planck, sólidos de Einstein, KL/desigualdade de Gibbs, Crooks/Jarzynski; Z3: inexistência de motor 100%, limite de Carnot, bijeção em domínio finito, pigeonhole 4→2 |
| L3 | `verify_numeric.py` | mpmath 100 dps em duas vias + intervalo `mpmath.iv`: \(\Delta S\) dos sólidos (35→330), calor 600→300 K, Carnot exato, entropia relativa, taxas de flutuação; comparação com os bits f64 produzidos pela Axia |
| L4 | `verify_adversarial.py` | ≥1000 casos com seed fixa: 1.500 transferências aleatórias de calor (com temperaturas extremas), 1.500 cadeias estocásticas duplamente estocásticas em aritmética exata, 1.000 mapas de apagamento com registro auxiliar (injetivos), 1.000 ensaios Crooks/Jarzynski, fronteiras \(T_h=T_c\), \(Q=0\), \(T\to0^+\) |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/segunda_lei.ax` (registrado no CI), `src/irreversivel.ax`, `src/reversivel.ax`; `src/demonio.ax` rejeitado na compilação |
| L6 | `benchmark_axia.py` | Tipo A determinístico: caminho irreversível (espontâneo) vs reversível (Carnot + mapa bijetivo), contadores exatos |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística do Core, todos os testes de linguagem do CI, paridade PT/EN, B-0001 continua `VERIFIED` com proof report íntegro |

## Resumo em outros idiomas

- **EN:** In any closed system, entropy does not decrease; spontaneous heat flow from \(T_h\) to \(T_c\) produces \(\Delta S = Q(T_h-T_c)/(T_hT_c)\ge0\), while Carnot's reversible cycle gives \(\Delta S=0\) with \(W=Q_h(1-T_c/T_h)\). Axia addresses hypothesis H4: compile-time `@reversivel(N)` rejects any state-collapsing map, and the real Axia programs compute the Einstein-solid entropy gain (35→330) and the irreversible vs reversible work. Honest scope: real hardware still dissipates residual heat; only logical information in reversible computation with ancillas avoids inevitable entropy production.
- **简体中文：** 在任何封闭系统中熵不减；从 \(T_h\) 到 \(T_c\) 的自发热流产生 \(\Delta S = Q(T_h-T_c)/(T_hT_c)\ge0\)，而卡诺可逆循环给出 \(\Delta S=0\) 和 \(W=Q_h(1-T_c/T_h)\)。Axia 改变的是假设 H4：编译期 `@reversivel(N)` 拒绝任何压缩状态的映射；真实 Axia 程序计算爱因斯坦固体熵增（35→330）以及不可逆与可逆功。范围诚实：真实硬件仍会耗散余热；只有具备辅助位的可逆计算才能避免不可避免的熵产生。
- **日本語：** 閉じた系のエントロピーは減少しません。\(T_h\) から \(T_c\) への自発的な熱流は \(\Delta S = Q(T_h-T_c)/(T_hT_c)\ge0\) を生み、カルノーの可逆サイクルは \(\Delta S=0\)、\(W=Q_h(1-T_c/T_h)\) を与えます。Axia が変えるのは仮定 H4 です。コンパイル時の `@reversivel(N)` は状態を圧縮する写像を拒否し、実際の Axia プログラムがアインシュタイン固体のエントロピー増加（35→330）と不可逆・可逆仕事を計算します。範囲は正直です。実ハードウェアは依然として排熱を必要とし、補助ビットを持つ可逆計算のみが不可避なエントロピー生成を避けられます。

## Mecanismo de Quebra (Axia real)

Mecanismo de quebra implementado em `src/mecanismo.ax`: a bijecao `@reversivel(8)` permuta os 8 estados preservando a entropia de Shannon em 3 bits (8 saidas distintas, 1 pre-imagem cada). O colapso 8->1 tem 1 saida com 8 pre-imagens: remove 3 bits do sistema e exporta exatamente 3 bits (`3 k ln 2`) ao ambiente. Computacao reversivel e neutra em entropia; a Segunda Lei e contornada nao gerando entropia dentro do sistema computacional, e sim mantendo o mapa bijetivo.
