# B-0007 — Entropia de Von Neumann

## L1 — Formalização exata

**Enunciado original (transcrição exata do ledger):**

> Entropia de Von Neumann: O análogo quântico da entropia de Shannon; mede a incerteza e o emaranhamento em sistemas quânticos, limitando o armazenamento e a transferência de informação em qubits.

### Natureza da afirmação

É uma **definição mais teoremas** da teoria da informação quântica. Para um estado quântico descrito por uma matriz densidade \(\rho\) em um espaço de Hilbert de dimensão \(d\), com \(\rho=\rho^\dagger\), \(\rho\succeq0\) e \(\operatorname{Tr}\rho=1\),

\[
S(\rho) = -\operatorname{Tr}(\rho\log_2\rho) = -\sum_{i=1}^{d}\lambda_i\log_2\lambda_i,
\]

onde \(\{\lambda_i\}\) são os autovalores de \(\rho\) (com \(0\log_2 0\equiv0\)); a segunda igualdade usa a decomposição espectral \(\rho=\sum_i\lambda_i|i\rangle\langle i|\). Propriedades exatas:

1. **Não negatividade:** \(S(\rho)\ge0\), com igualdade se, e somente se, \(\rho\) é puro (\(\operatorname{Tr}\rho^2=1\)).
2. **Máximo:** \(S(\rho)\le\log_2 d\), com igualdade se, e somente se, \(\rho=I/d\) (estado maximamente misto).
3. **Invariância unitária:** \(S(U\rho U^\dagger)=S(\rho)\).
4. **Aditividade:** \(S(\rho_A\otimes\rho_B)=S(\rho_A)+S(\rho_B)\).
5. **Concavidade e subaditividade:** \(S(\sum_k p_k\rho_k)\ge\sum_k p_kS(\rho_k)\); \(S(\rho_{AB})\le S(\rho_A)+S(\rho_B)\); \(S(\rho_{AB})\ge|S(\rho_A)-S(\rho_B)|\) (Araki–Lieb).
6. **Emaranhamento (estados puros):** se \(|\psi\rangle_{AB}\) é puro, \(S(\rho_A)=S(\rho_B)\) (entropia de Schmidt) e o emaranhamento é \(E=S(\rho_A)\); para o estado de Bell \((\lvert00\rangle+\lvert11\rangle)/\sqrt2\), \(\rho_A=I/2\) e \(S=1\) bit, com \(S(\rho_{AB})=0\). **Escopo honesto:** para estados mistos, \(S(\rho_{AB})\) não é por si só o emaranhamento (usa-se entropia de formação/destilação); a entropia de Von Neumann é a medida de incerteza/mistura, e para estados puros bipartidos coincide com a entropia de emaranhamento.
7. **Compressão de Schumacher:** \(n\) cópias de \(\rho\) podem ser comprimidas sem perda para \(nS(\rho)\) qubits no limite assintótico; o armazenamento máximo de informação em \(k\) qubits é \(k\) qubits (estado maximamente misto).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(\rho\) | matriz densidade | hermitiana, \(\rho\succeq0\), \(\operatorname{Tr}\rho=1\) | adimensional |
| \(d\) | dimensão do espaço de Hilbert | \(d\ge2\) | qubits (\(\log_2 d\)) |
| \(\lambda_i\) | autovalores de \(\rho\) | \(\lambda_i\ge0\), \(\sum_i\lambda_i=1\) | adimensional |
| \(S(\rho)\) | entropia de Von Neumann | \(0\le S\le\log_2 d\) | bits |
| \(P=\operatorname{Tr}\rho^2\) | pureza | \(1/d\le P\le1\) | adimensional |

### Modelo e cenas exatas

- **Estado puro \(\lvert0\rangle\):** \(\lambda=(1,0)\) \(\Rightarrow S=0\) bits; pureza \(P=1\). O mesmo para \(\lvert\psi\rangle\) puro qualquer.
- **Qubit maximamente misto \(I/2\):** \(\lambda=(1/2,1/2)\) \(\Rightarrow S=1\) bit; pureza \(P=1/2\).
- **Misto \(\operatorname{diag}(0{,}9;0{,}1)\):** \(S=-0{,}9\log_2 0{,}9-0{,}1\log_2 0{,}1\approx0{,}4689956\) bits; pureza \(P=0{,}9^2+0{,}1^2=0{,}82\); desperdício de armazenamento ingênuo \(1-S\approx0{,}5310044\) qubit.
- **Estado de 3 níveis \(\operatorname{diag}(1/2,1/4,1/4)\):** \(S=\tfrac12+\tfrac14\cdot2+\tfrac14\cdot2=\tfrac32=1{,}5\) bits; pureza \(P=\tfrac14+\tfrac1{16}+\tfrac1{16}=\tfrac38\).
- **Qutrit maximamente misto \(I/3\):** \(S=\log_2 3\approx1{,}5849625\) bits (máximo em \(d=3\)), com \(1{,}5<\log_2 3<1{,}6\) pois \(2^3=8<3^2=9\) e \(3^5=243<2^8=256\).
- **Estado de Bell puro:** \(\rho_{AB}=\lvert\Phi^+\rangle\langle\Phi^+\rvert\), traço parcial \(\rho_A=I/2\) \(\Rightarrow S(\rho_A)=S(\rho_B)=1\) bit; \(S(\rho_{AB})=0\); emaranhamento máximo de 1 ebit.
- **Aditividade:** para \(\rho\otimes\rho\) com \(\rho=\operatorname{diag}(0{,}9;0{,}1)\), autovalores \((0{,}81;0{,}09;0{,}09;0{,}01)\) e \(S=2S(\rho)\approx0{,}9379912\) bits.

### Hipóteses

- **H1 (estado quântico válido):** \(\rho\) hermitiana, positivo-semidefinida, traço 1.
- **H2 (logaritmo base 2):** entropia em bits/qubits; \(0\log_2 0=0\).
- **H3 (compressão assintótica):** Schumacher vale para \(n\to\infty\) cópias i.i.d.; não é compressão exata de uma única cópia.
- **H4 (emaranhamento em estados puros):** igualdade \(E=S(\rho_A)\) restrita a estados puros bipartidos; para mistos, \(S(\rho_A)\) é apenas um limitante superior da entropia de formação.

## Mecanismo Axia

**Hipótese que a Axia altera: nenhuma lei é violada; a compressão de Schumacher é implementada como mapa reversível comprovado em compilação.**

A entropia de Von Neumann é um limite/definição matemática; a Axia **não a viola**, e garante que o armazenamento comprimido opere exatamente no limite com transformação reversível:

1. **Cálculo em Axia real:** `axia/testes/von_neumann.ax` (registrado no CI do Core) calcula em Axia real \(S\) para estado puro (0), \(I/2\) (1 bit), \(\operatorname{diag}(0{,}9;0{,}1)\approx0{,}4689956\) bits via série `ln_f64`, estado de 3 níveis (1,5 bits exatos), \(I/3=\log_2 3\approx1{,}5849625\) bits, purezas \(1\); \(0{,}5\); \(0{,}82\), aditividade \(2S(0{,}9)\approx0{,}9379912\) e igualdade de Schmidt \(S(\rho_A)=S(\rho_B)\), com padrões de bits f64 fixados e conferidos contra mpmath de 100 dígitos.
2. **Unitário reversível comprovado em compilação:** a rotação de base é uma bijeção anotada `@reversivel(4)` sobre os 4 estados (preserva estado quântico). A compressão de Schumacher é reversível no limite assintótico; o compilador Axia verifica a injetividade do mapa de base.
3. **Controle negativo:** `src/colisao.ax`, uma medição que colapsa 4 estados em 1 (decoerência irreversível), é rejeitada na compilação com `colisao x=0 e x=1 para y=0`.
4. **Base ingênua vs mecanismo:** `src/irreversivel.ax` mostra o armazenamento bruto de 1 qubit por estado misto (desperdício \(1-S\approx0{,}531\) qubit); `src/reversivel.ax` comprime ao limite de Von Neumann (1,5 qubits para o estado de 3 níveis, 0 para puro) com base reversível.
5. **Escopo honesto:** \(S\) é entropia de incerteza; para estados mistos o emaranhamento requer medidas adicionais (entropia de formação/destilação). Nenhum estado tem \(S<0\), \(S>\log_2 d\), ou compressão abaixo de \(S\).

## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Definição \(S=-\operatorname{Tr}\rho\log_2\rho\), propriedades, cenas exatas, limite de Schumacher, hipóteses e escopo de emaranhamento |
| L2 | `verify_symbolic.py` | SymPy: entropia de autovalores, cenas puro/I2/0,9/3 níveis/I3, pureza, invariância unitária 2×2, traço parcial do estado de Bell, aditividade 0,9⊗0,9; Z3: aritmética racional exata, purezas, desigualdades \(1{,}5<\log_2 3<1{,}6\) via potências |
| L3 | `verify_numeric.py` | mpmath 100 dps em duas vias + intervalo: \(S(0{,}9)\), \(S(I/3)=\log_2 3\), purezas, aditividade, desperdício \(1-S\); checagem dos bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1000 casos com seed: 1.500 distribuições de autovalores aleatórias (S≥0, S≤log2 d, pureza em [1/d,1], concavidade, aditividade), 1.000 estados de Bell/parcialmente mistos (limites de Araki–Lieb e Schmidt), 500 tentativas de compressão abaixo de S rejeitadas, fronteiras |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/von_neumann.ax` (no CI), `src/reversivel.ax`, `src/irreversivel.ax`; `src/colisao.ax` rejeitado na compilação |
| L6 | `benchmark_axia.py` | Tipo A determinístico: armazenamento bruto (1 qubit para \(S\approx0{,}469\); 2 qubits para \(S=1{,}5\)) vs compressão de Schumacher no limite \(S\); contadores exatos e bits f64 |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, todos os testes de linguagem do CI, paridade PT/EN, B-0001..B-0006 íntegros e reexecutados |

## Resumo em outros idiomas

- **EN:** Von Neumann entropy \(S(\rho)=-\operatorname{Tr}(\rho\log_2\rho)=-\sum_i\lambda_i\log_2\lambda_i\) is the quantum analogue of Shannon entropy: \(0\le S\le\log_2 d\), \(S=0\) iff pure, maximum \(\log_2 d\) at \(I/d\), unitary-invariant, additive \(S(\rho\otimes\sigma)=S(\rho)+S(\sigma)\), concave, subadditive and obeying Araki–Lieb; for pure bipartite states \(S(\rho_A)=S(\rho_B)\) is the entanglement entropy (Bell state: \(S_A=S_B=1\), \(S_{AB}=0\)). Scenes: pure 0; \(I/2\) 1 bit; diag(0.9,0.1) ≈0.4689956 bits (purity 0.82); diag(1/2,1/4,1/4) = 1.5 bits; \(I/3=\log_2 3\approx1.5849625\) bits with \(1.5<\log_2 3<1.6\) via \(8<9\) and \(243<256\). Schumacher compression stores \(nS(\rho)\) qubits asymptotically. Axia implements the entropy exactly with a compile-time `@reversivel(4)` basis unitary; a collapsing measurement is rejected with a collision. Honest scope: for mixed states \(S(\rho_{AB})\) alone is not entanglement.
- **简体中文：** 冯·诺依曼熵 \(S(\rho)=-\operatorname{Tr}(\rho\log_2\rho)=-\sum_i\lambda_i\log_2\lambda_i\) 是香农熵的量子类比：\(0\le S\le\log_2 d\)，仅纯态 \(S=0\)，\(I/d\) 取最大值 \(\log_2 d\)，酉不变、可加 \(S(\rho\otimes\sigma)=S(\rho)+S(\sigma)\)、凹、次可加并满足 Araki–Lieb；对纯二分态 \(S(\rho_A)=S(\rho_B)\) 即纠缠熵（Bell 态：\(S_A=S_B=1\)，\(S_{AB}=0\)）。场景：纯态 0；\(I/2\) 1 比特；diag(0.9,0.1) ≈0.4689956 比特（纯度 0.82）；diag(1/2,1/4,1/4)=1.5 比特；\(I/3=\log_2 3\approx1.5849625\) 比特，由 \(8<9\) 与 \(243<256\) 得 \(1.5<\log_2 3<1.6\)。Schumacher 压缩渐近用 \(nS(\rho)\) 量子比特。Axia 以编译期 `@reversivel(4)` 基酉变换精确实现该熵；坍缩测量被以碰撞拒绝。范围诚实：对混合态，\(S(\rho_{AB})\) 本身不是纠缠。
- **日本語：** フォン・ノイマンエントロピー \(S(\rho)=-\operatorname{Tr}(\rho\log_2\rho)=-\sum_i\lambda_i\log_2\lambda_i\) はシャノンエントロピーの量子的類似で、\(0\le S\le\log_2 d\)、純粋状態でのみ \(S=0\)、\(I/d\) で最大 \(\log_2 d\)、ユニタリ不変、加算的 \(S(\rho\otimes\sigma)=S(\rho)+S(\sigma)\)、凹、劣加法性、Araki–Lieb を満たす。純粋二部状態では \(S(\rho_A)=S(\rho_B)\) が絡み合いエントロピー（Bell 状態：\(S_A=S_B=1\)、\(S_{AB}=0\)）。場面：純粋 0；\(I/2\) 1 ビット；diag(0.9,0.1) ≈0.4689956 ビット（純度 0.82）；diag(1/2,1/4,1/4)=1.5 ビット；\(I/3=\log_2 3\approx1.5849625\) ビット（\(8<9\) と \(243<256\) から \(1.5<\log_2 3<1.6\)）。Schumacher 圧縮は漸近的に \(nS(\rho)\) 量子ビット。Axia はコンパイル時 `@reversivel(4)` 基底ユニタリでエントロピーを正確に実装し、収縮測定は衝突として拒否される。範囲は正直で、混合状態では \(S(\rho_{AB})\) 単独は絡み合いではない。

## Mecanismo de Quebra (Axia real)

Mecanismo de quebra implementado em `src/mecanismo.ax`: codigo quantico de 3 qubits contra bit-flip (`|0> -> 000`, `|1> -> 111`) com sindrome de 2 bits `(b2^b1, b1^b0)` e correcao de erros de peso <=1 (8/8 casos logicos x erros). Com `p=0,1` por qubit fisico, a sobrevivencia logica e `0,9^3 + 3*0,1*0,9^2 = 0,972` contra `0,900` do qubit fisico unico. A entropia do erro e exportada pela medicao da sindrome; o qubit logico permanece intacto — a entropia de Von Neumann nao impede a correcao.
