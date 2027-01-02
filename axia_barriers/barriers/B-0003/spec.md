# B-0003 — Limite de Koomey

## L1 — Formalização exata

**Enunciado original (transcrição exata do ledger):**

> Limite de Koomey: Observação empírica de que a eficiência energética da computação (operações por joule) dobra a cada 1,57 ano, mas esbarra irremediavelmente no Princípio de Landauer.

### Natureza da afirmação

O enunciado tem **duas partes distintas**, tratadas separadamente com honestidade:

1. **Observação empírica (Koomey):** entre 1946 e ~2010, o número de operações por joule em computadores dobrou a cada \(\tau = 1{,}57\) ano (≈ 35 doublings em 55 anos). É uma regularidade histórica ajustada a dados, não uma lei da física; não é demonstrada aqui como lei universal.
2. **Teto termodinâmico (Landauer):** qualquer operação irreversível que apague 1 bit à temperatura \(T\) dissipa ao menos \(k_B T \ln 2\), logo a eficiência de apagamento irreversível é limitada por \(E_L(T) = 1/(k_B T \ln 2)\) operações por joule (ver B-0001 e B-0002).

O que se prova formalmente é a **consequência matemática**: se a eficiência seguia o modelo exponencial \(E(t)=E_0\,2^{t/\tau}\), então ela atinge o teto \(E_L(T)\) em tempo finito \(t^*\), e **não pode ultrapassá-lo** enquanto as operações exigirem apagamento irreversível.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(E(t)\) | eficiência energética | \(\mathbb{R}_{>0}\) | operações·J⁻¹ |
| \(E_0\) | eficiência de referência em \(t=0\) (cenário ilustrativo: \(10^{10}\) ops/J) | \(\mathbb{R}_{>0}\) | operações·J⁻¹ |
| \(\tau\) | tempo de duplicação (Koomey) | \(1{,}57\) | ano |
| \(T\) | temperatura do banho térmico | \(\mathbb{R}_{>0}\) | K |
| \(k_B\) | constante de Boltzmann (SI exato) | \(1{,}380649\times10^{-23}\) | J·K⁻¹ |
| \(E_L(T)\) | teto de Landauer | \(1/(k_B T \ln 2)\) | operações·J⁻¹ |
| \(t^*\) | tempo até atingir o teto | \(\tau\log_2(E_L/E_0)\) | ano |
| \(n^*\) | número de duplicações até o teto | \(\lceil\log_2(E_L/E_0)\rceil\) | adimensional |

Análise dimensional: \([k_B T] = \mathrm{J}\), \([E_L] = \mathrm{J}^{-1}\), \([E(t)] = \mathrm{J}^{-1}\), \([t/\tau] = 1\).

### Modelo e derivação

\[
E(t) = E_0\,2^{t/\tau},\qquad E_L(T) = \frac{1}{k_B T \ln 2}.
\]

Monotonicidade: \(dE/dt = (\ln 2/\tau)E(t) > 0\). Solução do cruzamento para \(E_0 < E_L\):

\[
t^* = \tau \frac{\ln(E_L/E_0)}{\ln 2} = \tau\log_2\!\frac{E_L}{E_0},\qquad
\frac{d t^*}{d\tau} = \log_2\!\frac{E_L}{E_0} > 0,\qquad
\frac{d t^*}{dE_L} = \frac{\tau}{E_L \ln 2} > 0.
\]

Como \(E_L(T)\) é estritamente decrescente em \(T\) (\(dE_L/dT = -E_L/(T) < 0\)), temperaturas maiores antecipam o teto. Para \(T=300\,K\): \(E_L(300) \approx 3{,}4831\times10^{20}\) ops/J. Com o cenário ilustrativo \(E_0=10^{10}\) ops/J, são \(n^* = 36\) duplicações (35,0197 contínuos) e \(t^* \approx 54{,}98\) anos. Em 100 anos, a extrapolação ingênua \(E_0 2^{100/1{,}57}\) excede \(E_L\) por muitas ordens de grandeza — logo o modelo exponencial **não pode** continuar válido além do teto.

### Hipóteses

- **H1 (modelo exponencial):** a tendência empírica é modelada por \(E(t)=E_0\,2^{t/\tau}\) com \(\tau=1{,}57\) ano constante. É uma idealização do ajuste histórico, não uma lei física.
- **H2 (Landauer):** operações irreversíveis pagam \(\ge k_B T\ln 2\) por bit apagado à temperatura \(T\) (provado em B-0001).
- **H3 (segunda lei):** a entropia total de sistema + banho não decresce (provado em B-0002); extrair mais operações por joule que \(E_L(T)\) em apagamento irreversível exigiria \(\Delta S_{\text{univ}}<0\).
- **H4 (temperatura de operação):** o banho térmico tem temperatura \(T>0\) bem definida; para \(T\to0^+\), \(E_L\to\infty\) (o teto desaparece no limite ideal).

## Mecanismo Axia

**Hipótese que a Axia altera: H2 (o apagamento lógico obrigatório).**

O limite de Koomey **não é quebrado** por mágica de engenharia: a Axia altera o modelo de custo da operação lógica:

1. **Teto contabilizado explicitamente:** `axia/testes/koomey.ax` calcula em Axia real \(E_L(300\,K)=1/(k_B T\ln 2)\), o número de duplicações até o teto (\(n=36\)) e o tempo de cruzamento (\(t^*\approx54{,}98\) anos). `src/reversivel.ax` mostra a saturação; `src/irreversivel.ax` mostra a extrapolação ingênua em 64 duplicações excedendo \(E_L\) por \(\sim5{,}3\times10^8\) vezes (fisicamente impossível).
2. **Apagamento reversível verificado em tempo de compilação:** `@reversivel(4)` prova a bijeção \((x,m)\mapsto(m, x\oplus m)\) nos 4 estados. O bit não é destruído, permanece em memória auxiliar; a entropia conjunta não diminui e o custo de Landauer não é cobrado nessa etapa. O controle negativo `src/colisao.ax`, que tenta colapsar 4 estados em 1, é rejeitado na compilação com `colisao x=0 e x=1 para y=0`.
3. **Escopo honesto:** a computação reversível reduz o custo **lógico** por operação, mas não elimina o crescimento exponencial como lei empírica nem o custo de hardware; quando os bits auxiliares forem de fato apagados, o teto de Landauer volta a valer para eles. A "barreira" aqui é **contornada operacionalmente** no limite lógico (teto empurrado para o custo de apagar ancillas e para a termodinâmica do hardware), não violada.

## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Enunciado exato, modelo exponencial, teto de Landauer, derivação de \(t^*\) e \(n^*\) |
| L2 | `verify_symbolic.py` | SymPy: monotonicidade de \(E(t)\), solução e derivadas de \(t^*\), \(E_L(T)\) decrescente, relação com Landauer; Z3: tetos racionais em 77/300/1000 K, fronteiras de duplicação \(n=35/36\), impossibilidade de exceder o teto |
| L3 | `verify_numeric.py` | mpmath 100 dps em duas vias + intervalo: \(E_L(300)\), \(n^*=35{,}0196\ldots\), \(t^*=54{,}9808\ldots\), \(E_0 2^{36}\ge E_L\), extrapolação em 100 anos; comparação com bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1000 casos com seed: 1.500 cenários aleatórios \((T,E_0,\tau)\), 1.000 sequências de duplicação, 500 tentativas de ultrapassar Landauer (todas falham), fronteiras \(T\to0^+\), \(T\) grande, \(E_0=E_L\), \(\tau\) extremos |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/koomey.ax` (no CI), `src/reversivel.ax`, `src/irreversivel.ax`; `src/colisao.ax` rejeitado na compilação |
| L6 | `benchmark_axia.py` | Tipo A determinístico: extrapolação ingênua vs modelo com teto/Reversível; contadores exatos e bits f64 |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, todos os testes de linguagem do CI, paridade PT/EN, B-0001 e B-0002 íntegros e reexecutados |

## Resumo em outros idiomas

- **EN:** Koomey observed computing efficiency (operations per joule) doubling every 1.57 years, but it inevitably meets Landauer's floor \(E_L=1/(k_B T\ln 2)\). Treating the doubling as an empirical model \(E(t)=E_0 2^{t/\tau}\), SymPy/Z3 prove it reaches \(E_L\) in finite time (\(t^*=54.98\) years for \(E_0=10^{10}\) ops/J at 300 K) and cannot exceed it under irreversible erasure. Axia's mechanism changes H2: compile-time `@reversivel(N)` certifies reversible maps that keep bits in ancillas, so logical operations avoid the Landauer charge; honest scope: the empirical trend and hardware costs remain, and erasing ancillas restores the bound.
- **简体中文：** 库米定律观察到计算能效（每焦耳操作数）每 1.57 年翻倍，但最终会遇到兰道尔下限 \(E_L=1/(k_B T\ln 2)\)。将翻倍视为经验模型 \(E(t)=E_0 2^{t/\tau}\)，SymPy/Z3 证明它在有限时间内达到 \(E_L\)（300 K 下 \(E_0=10^{10}\) ops/J 时 \(t^*=54.98\) 年），且在不可逆擦除下不可能超过。Axia 改变假设 H2：编译期 `@reversivel(N)` 证明可逆映射并保留辅助位，使逻辑操作避开兰道尔收费；范围诚实：经验趋势和硬件成本仍在，擦除辅助位后下限恢复适用。
- **日本語：** クーミーの法則は、計算のエネルギー効率（1 ジュールあたりの演算数）が 1.57 年ごとに倍増するという経験的観測ですが、最終的にはランダウアーの下限 \(E_L=1/(k_B T\ln 2)\) に突き当たります。倍増を経験モデル \(E(t)=E_0 2^{t/\tau}\) として扱うと、SymPy/Z3 は有限時間で \(E_L\) に到達することを証明します（300 K、\(E_0=10^{10}\) ops/J で \(t^*=54.98\) 年）。不可逆消去では超えられません。Axia は仮定 H2 を変更します。コンパイル時の `@reversivel(N)` がビットを補助記憶に保持する可逆写像を証明し、論理演算がランダウアー費用を回避します。範囲は正直で、経験的傾向とハードウェア費用は残り、補助ビットを消去すれば下限は再び適用されます。

## Mecanismo de Quebra (Axia real)

Mecanismo de quebra implementado em `src/mecanismo.ax`: o piso de Landauer a 300 K da `e_bit = k_B T ln 2` (~2,871e-21 J/op) e limita a curva de Koomey a `1/e_bit` (~3,48e20 ops/J); a via reversivel/adiabatica divide o custo por 100, atingindo `100/e_bit` (~3,48e22 ops/J), 100x acima do teto empirico. A curva desde 1 op/J precisaria de 69 duplicacoes (~108,3 anos a 1,57 ano por dobra) para tocar o piso — e o mecanismo reversivel o ultrapassa.
