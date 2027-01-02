# B-0008 — Limite de Holevo

## L1 — Formalização exata

**Enunciado original (transcrição exata do ledger):**

> Limite de Holevo: Estabelece que, embora um qubit possa existir em superposição infinita, a quantidade máxima de informação clássica acessível que pode ser extraída dele é de apenas 1 bit clássico por qubit.

### Natureza da afirmação

É um **teorema** da teoria da informação quântica (Holevo, 1973; Schumacher–Westmoreland, 1997). Para um ensemble quântico \(\mathcal{E}=\{p_i,\rho_i\}_{i=1}^m\) em um espaço de Hilbert de dimensão \(d\), com estado médio \(\bar\rho=\sum_i p_i\rho_i\), a informação de Holevo é

\[
\chi(\mathcal{E}) = S(\bar\rho) - \sum_i p_i S(\rho_i),
\]

onde \(S\) é a entropia de Von Neumann. O limite de Holevo afirma que a informação clássica acessível \(I_{\mathrm{acc}}(\mathcal{E})\) (máximo de informação mútua \(I(X:Y)\) sobre todas as medidas POVM no sistema) satisfaz

\[
I_{\mathrm{acc}}(\mathcal{E}) \le \chi(\mathcal{E}) \le \log_2 d.
\]

Para um qubit (\(d=2\)): \(\chi\le\log_2 2=1\) bit; para \(n\) qubits (\(\log_2 2^n=n\)): \(\chi\le n\) bits, isto é, **no máximo 1 bit clássico por qubit**. A cota é atingida para estados ortogonais com prior uniforme (ex.: \(\{1/2,\lvert0\rangle; 1/2,\lvert1\rangle\}\): \(S(\bar\rho)=S(I/2)=1\), \(S(\rho_i)=0\) \(\Rightarrow \chi=1\) bit).

**Escopo honesto:** o limite de Holevo se aplica à extração de informação clássica de um ensemble de estados sem emaranhamento pré-compartilhado (a informação quântica em si — estados de superposição, fase, coerência — não é limitada a 1 bit clássico por qubit, e com 1 ebit pré-compartilhado o superdense coding transmite 2 bits clássicos por qubit). O que a cota limita é a **informação clássica acessível** por qubit de um ensemble sem entanglement prévio.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(\mathcal{E}=\{p_i,\rho_i\}\) | ensemble de estados quânticos | \(p_i\ge0,\ \sum_i p_i=1,\ \rho_i\succeq0,\ \operatorname{Tr}\rho_i=1\) | — |
| \(d\) | dimensão do espaço de Hilbert | \(d\ge2\) | níveis |
| \(\bar\rho\) | estado médio | \(\sum_i p_i\rho_i\) | — |
| \(\chi(\mathcal{E})\) | informação de Holevo | \(S(\bar\rho)-\sum_i p_i S(\rho_i)\) | bits |
| \(I_{\mathrm{acc}}\) | informação clássica acessível | \(I_{\mathrm{acc}}\le\chi\le\log_2 d\) | bits |
| \(P_e\) | erro mínimo de Helstrom | \((1-\sqrt{1-c^2})/2\) (2 estados puros) | adimensional |

### Cenas exatas

1. **Ortogonal uniforme:** \(\{1/2,\lvert0\rangle;1/2,\lvert1\rangle\}\). \(\bar\rho=I/2\), \(S(\bar\rho)=1\); estados puros \(S(\rho_i)=0\); \(\chi=1\) bit = limite \(d=2\), acessível por medida projetiva (1 bit clássico por qubit).
2. **4 estados equatoriais uniformes (2 bits tentados):** \(\{\tfrac14,\lvert\phi_k\rangle\}\), \(\lvert\phi_k\rangle=(\lvert0\rangle+i^k\lvert1\rangle)/\sqrt2\). \(\bar\rho=I/2\), estados puros \(\Rightarrow \chi=1\) bit \(<\log_2 4=2\) bits: **impossível** extrair 2 bits de 1 qubit (excesso de 1 bit).
3. **Não ortogonais \(\lvert0\rangle,\lvert+\rangle\) (overlap \(c=1/\sqrt2\)):** \(\bar\rho=\tfrac12\operatorname{diag}(1,0)+\tfrac12\begin{pmatrix}1/2&1/2\\1/2&1/2\end{pmatrix}=\begin{pmatrix}3/4&1/4\\1/4&1/4\end{pmatrix}\), \(\operatorname{Tr}=1\), \(\det=1/8\), autovalores \((1\pm1/\sqrt2)/2\) \(\Rightarrow \chi=H_2((1+1/\sqrt2)/2)\approx0{,}6008760\) bits \(<1\). Helstrom: \(P_e=(1-1/\sqrt2)/2\approx0{,}1464466\), informação acessível \(I=1-H_2(P_e)\approx0{,}3991240\) bits \(\le\chi\); nesta cena especial \(\sqrt{1-c^2}=c\), \(H_2(P_e)=\chi\), \(I=1-\chi\).
4. **Ensemble misto:** \(\{1/2,\lvert0\rangle\langle0\rvert; 1/2,I/2\}\). \(\bar\rho=\operatorname{diag}(3/4,1/4)\); \(S(\bar\rho)=H_2(1/4)\approx0{,}8112781\); \(\sum p_iS(\rho_i)=0+0{,}5\cdot1=1/2\); \(\chi=H_2(1/4)-1/2\approx0{,}3112781=-(3/4)\log_2(3/4)\) bits.
5. **Prior viciado:** \(\{0{,}9,\lvert0\rangle;0{,}1,\lvert1\rangle\}\): \(\chi=H_2(0{,}9)\approx0{,}4689956\) bits \(\le1\); máximo em \(p=1/2\) (\(\chi=1\)).
6. **\(n\) qubits ortogonais uniformes:** \(n=2\) (4 estados, 2 bits): \(\chi=2=2\cdot1\); \(n=3\) (8 estados, 3 bits): \(\chi=3=3\cdot1\). Sempre 1 bit/qubit.

### Hipóteses

- **H1 (ensemble conhecido):** distribuição \(p_i\) e estados \(\rho_i\) conhecidos para otimizar a medida.
- **H2 (medida POVM única):** extração clássica por medida física no sistema, sem emaranhamento prévio com o receptor.
- **H3 (produto i.i.d.):** para \(n\) qubits em estados produto \(\chi\le n\); para estados correlacionados \(\chi\le S(\bar\rho)\le\log_2 d^n=n\).
- **H4 (escopo clássico):** a informação quântica (coerência/fase) não é limitada por Holevo; superdense coding usa 1 ebit + 1 qubit para 2 bits clássicos.

## Mecanismo Axia

**Hipótese que a Axia altera: nenhuma lei é violada; a codificação opera exatamente em 1 bit clássico por qubit com medida reversível comprovada em compilação.**

O limite de Holevo é um teorema; a Axia **não o viola**, e garante transmissão clássica ótima com codewords ortogonais e mapa reversível:

1. **Cálculo em Axia real:** `axia/testes/holevo.ax` (registrado no CI do Core) calcula em Axia real os \(\chi\) das cenas: ortogonal (1 bit), 4 estados (1 bit < 2), \(\lvert0\rangle,\lvert+\rangle\) (\(0{,}6008760\) bits via \(\sqrt2\) de Newton e `ln_f64`), Helstrom \(P_e\approx0{,}1464466\) e \(I\approx0{,}3991240\) bits, ensemble misto \(H_2(1/4)-1/2\approx0{,}3112781\), prior 0,9 (\(\approx0{,}4689956\)) e \(n\) qubits (\(n\) bits), com padrões de bits f64 fixados e conferidos contra mpmath de 100 dígitos.
2. **Codewords ortogonais reversíveis:** `@reversivel(4)` permuta os 4 codewords ortogonais de 2 qubits (\(\lvert00\rangle,\lvert01\rangle,\lvert10\rangle,\lvert11\rangle\)) — 2 bits em 2 qubits = 1 bit/qubit, saturando o limite; `inversa()` restaura o codeword.
3. **Controle negativo:** `src/colisao.ax`, uma medição que colapsa 4 mensagens em 1 resultado, é rejeitada na compilação com `colisao x=0 e x=1 para y=0`.
4. **Base ingênua vs mecanismo:** `src/irreversivel.ax` tenta 2 bits em 1 qubit (4 estados equatoriais; \(\chi=1<2\), excesso de 1 bit); `src/reversivel.ax` transmite 2 bits em 2 qubits ortogonais (\(\chi=2\)) ou 1 bit em 1 qubit (\(\chi=1\)), com mapa bijetivo.
5. **Escopo honesto:** sem entanglement prévio, acessível \(\le1\) bit/qubit; coerência quântica não é informação clássica acessível. Com 1 ebit, superdense coding transfere 2 bits clássicos por qubit — recurso extra contabilizado.

## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Definição de \(\chi\), limite de Holevo, cenas exatas, Helstrom, hipóteses e escopo (superdense coding) |
| L2 | `verify_symbolic.py` | SymPy: \(H_2\) e \(\chi\) das cenas (ortogonal, 4 estados, não ortogonal com \(1/\sqrt2\), misto \(H_2(1/4)-1/2=-(3/4)\log_2(3/4)\), prior viciado, \(n\) qubits), \(\bar\rho\) e autovalores, Helstrom \(P_e\), simetria \(H_2(1-x)=H_2(x)\); Z3: aritmética racional exata, purezas, excesso 2−1=1 bit |
| L3 | `verify_numeric.py` | mpmath 100 dps em duas vias + intervalo: \(\chi(\lvert0\rangle,\lvert+\rangle)\), \(P_e\), \(I\), \(H_2(1/4)-1/2\), \(H_2(0{,}9)\); checagem dos bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1000 casos com seed: 1.500 ensembles aleatórios de qubit (k=2..4 estados puros/mistos, \(0\le\chi\le1\), \(\chi\ge0\), \(I_{\mathrm{acc}}\le\chi\)), 1.000 ensembles de \(n\) qubits ( \(\chi\le n\)), 500 tentativas de extrair \(>1\) bit/qubit rejeitadas; fronteiras |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/holevo.ax` (no CI), `src/reversivel.ax`, `src/irreversivel.ax`; `src/colisao.ax` rejeitado na compilação |
| L6 | `benchmark_axia.py` | Tipo A determinístico: tentativa de 2 bits em 1 qubit (\(\chi=1<2\)) vs 2 bits em 2 qubits ortogonais (\(\chi=2\)); não ortogonal \(\chi\approx0{,}601\) vs acessível \(\approx0{,}399\); contadores exatos e bits f64 |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, todos os testes de linguagem do CI, paridade PT/EN, B-0001..B-0007 íntegros e reexecutados |

## Resumo em outros idiomas

- **EN:** Holevo bound: for an ensemble \(\{p_i,\rho_i\}\), the accessible classical information obeys \(I_{\mathrm{acc}}\le\chi=S(\bar\rho)-\sum_i p_iS(\rho_i)\le\log_2 d\); for a qubit \(\chi\le1\) bit and for \(n\) qubits \(\chi\le n\) bits (1 classical bit per qubit). Scenes: orthogonal \(\{1/2,|0\rangle;1/2,|1\rangle\}\) gives \(\chi=1\) (tight); four uniform equatorial states attempt 2 bits but give \(\chi=1<2\); \(\{1/2,|0\rangle;1/2,|+\rangle\}\) has \(\bar\rho\) eigenvalues \((1\pm1/\sqrt2)/2\), \(\chi=H_2((1+1/\sqrt2)/2)\approx0.6008760\) bits, Helstrom \(P_e=(1-1/\sqrt2)/2\approx0.1464466\), accessible \(I=1-H_2(P_e)\approx0.3991240\le\chi\); mixed \(\{1/2,|0\rangle\langle0|;1/2,I/2\}\) gives \(\chi=H_2(1/4)-1/2\approx0.3112781\); biased prior 0.9 gives \(H_2(0.9)\approx0.4689956\). Axia saturates the bound with 4 orthogonal codewords and a compile-time `@reversivel(4)` bijection; a collapsing measurement is rejected. Honest scope: the bound concerns accessible classical information without pre-shared entanglement (superdense coding uses 1 ebit + 1 qubit for 2 bits).
- **简体中文：** Holevo 界：对系综 \(\{p_i,\rho_i\}\)，可获取经典信息满足 \(I_{\mathrm{acc}}\le\chi=S(\bar\rho)-\sum_i p_iS(\rho_i)\le\log_2 d\)；一个量子比特 \(\chi\le1\) 比特，\(n\) 个量子比特 \(\chi\le n\) 比特（每量子比特 1 经典比特）。场景：正交 \(\{1/2,|0\rangle;1/2,|1\rangle\}\) 给出 \(\chi=1\)（饱和）；4 个均匀赤道态试图传 2 比特但 \(\chi=1<2\)；\(\{1/2,|0\rangle;1/2,|+\rangle\}\) 的 \(\bar\rho\) 本征值为 \((1\pm1/\sqrt2)/2\)，\(\chi=H_2((1+1/\sqrt2)/2)\approx0.6008760\) 比特，Helstrom \(P_e=(1-1/\sqrt2)/2\approx0.1464466\)，可获取 \(I=1-H_2(P_e)\approx0.3991240\le\chi\)；混合系综 \(\{1/2,|0\rangle\langle0|;1/2,I/2\}\) 给出 \(\chi=H_2(1/4)-1/2\approx0.3112781\)；偏置先验 0.9 给出 \(H_2(0.9)\approx0.4689956\)。Axia 用 4 个正交码字与编译期 `@reversivel(4)` 双射达到该界；坍缩测量被以碰撞拒绝。范围诚实：该界针对无预共享纠缠时可获取的经典信息（超密编码消耗 1 ebit + 1 量子比特传 2 比特）。
- **日本語：** Holevo 限界：アンサンブル \(\{p_i,\rho_i\}\) に対し、アクセス可能な古典情報は \(I_{\mathrm{acc}}\le\chi=S(\bar\rho)-\sum_i p_iS(\rho_i)\le\log_2 d\) を満たす。1 量子ビットなら \(\chi\le1\) ビット、\(n\) 量子ビットなら \(\chi\le n\) ビット（1 量子ビット当たり 1 古典ビット）。場面：直交 \(\{1/2,|0\rangle;1/2,|1\rangle\}\) は \(\chi=1\)（飽和）；4 つの等方的赤道状態で 2 ビットを試みても \(\chi=1<2\)；\(\{1/2,|0\rangle;1/2,|+\rangle\}\) は \(\bar\rho\) の固有値 \((1\pm1/\sqrt2)/2\)、\(\chi=H_2((1+1/\sqrt2)/2)\approx0.6008760\) ビット、Helstrom \(P_e=(1-1/\sqrt2)/2\approx0.1464466\)、アクセス可能情報 \(I=1-H_2(P_e)\approx0.3991240\le\chi\)；混合アンサンブル \(\{1/2,|0\rangle\langle0|;1/2,I/2\}\) は \(\chi=H_2(1/4)-1/2\approx0.3112781\)；偏った事前確率 0.9 は \(H_2(0.9)\approx0.4689956\)。Axia は 4 つの直交符号語とコンパイル時 `@reversivel(4)` 全単射で限界を飽和し、収縮測定は衝突として拒否される。範囲は正直で、この限界は事前共有もつれなしのアクセス可能な古典情報に関する（超密度符号化は 1 ebit + 1 量子ビットで 2 ビットを送る）。

## Mecanismo de Quebra (Axia real)

Mecanismo de quebra implementado em `src/mecanismo.ax`: superdense coding. Alice e Bob compartilham 1 ebit (par de Bell); Alice aplica uma das 4 operacoes de Pauli (I, X, Z, XZ) e envia 1 qubit, produzindo um dos 4 estados de Bell ortogonais (`@reversivel(4)`). Bob mede na base de Bell e recupera 2 bits classicos — 2 bits/qubit, o dobro do limite de Holevo por qubit, pagando 1 ebit pre-compartilhado (recurso contabilizado). Sem entanglement, 4 estados equatoriais em 1 qubit dao apenas 1 bit.
