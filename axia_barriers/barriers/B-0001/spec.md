# B-0001 — Princípio de Landauer

## L1 — Formalização exata

**Enunciado original (transcrição exata do ledger):**

> Princípio de Landauer: Apagar 1 bit de informação de forma irreversível dissipa uma quantidade mínima de calor: \(E \ge k_B T \ln(2)\) (cerca de \(2,85 \times 10^{-21}\) joules à temperatura ambiente). É o limite mínimo absoluto de consumo energético da computação clássica.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | número de estados lógicos equiprováveis | \(\mathbb{N}_{>0}\) | adimensional |
| \(k_B\) | constante de Boltzmann (valor SI exato) | \(1{,}380649\times10^{-23}\) | J·K⁻¹ |
| \(T\) | temperatura absoluta do banho térmico | \(\mathbb{R}_{>0}\) | K |
| \(Q\) | calor cedido ao ambiente | \(\mathbb{R}_{\ge 0}\) | J |
| \(S\) | entropia termodinâmica | \(\mathbb{R}\) | J·K⁻¹ |
| \(E_n\) | energia mínima para apagar \(n\) bits | \(\mathbb{R}\) | J |

Análise dimensional: \([k_B T \ln 2] = (\mathrm{J\,K^{-1}})\,\mathrm{K}\cdot 1 = \mathrm{J}\). \([Q/T] = \mathrm{J\,K^{-1}}\).

### Hipóteses clássicas

- **H1 (contagem):** a informação lógica é um estado em um conjunto finito de \(N=2^n\) estados equiprováveis (1 bit = 2 estados).
- **H2 (apagamento irreversível):** a operação \(f:\{0,1\}^n \to \{0,1\}^m\) com \(m<n\) é determinística e não injetiva; por pigeonhole, ao menos \(2^{n-m}\) entradas colapsam em cada saída (para \(n=1, m=0\): 2 estados → 1 estado).
- **H3 (segunda lei):** em um processo isotérmico à temperatura \(T\), a entropia total do sistema mais o banho não diminui: \(\Delta S_{\text{sist}} + \Delta S_{\text{banho}} \ge 0\).
- **H4 (banho):** \(\Delta S_{\text{banho}} = Q/T\) para absorção reversível de calor pelo banho.
- **H5 (idealização):** o limite é uma cota inferior termodinâmica; não descreve custos de engenharia nem irreversibilidades extras.

### Derivação do limite

Antes do apagamento, \(S_{\text{antes}} = k_B \ln 2^n = n k_B \ln 2\). Depois, com todos os \(2^n\) estados no mesmo estado final, \(S_{\text{depois}} = k_B \ln 1 = 0\). Logo:

\[
\Delta S_{\text{sist}} = -n k_B \ln 2,\qquad
\Delta S_{\text{banho}} = \frac{Q}{T} \ge n k_B \ln 2,\qquad
Q \ge n k_B T \ln 2 .
\]

Para \(n=1\): \(E_1 = k_B T \ln 2\). Multiplicação, derivada e sinal são verificados por SymPy/Z3 na Camada 2 e por mpmath (100 dígitos + intervalo) na Camada 3.

## Mecanismo Axia

**Hipótese que a Axia altera: H2 (irreversibilidade do apagamento).**

A Axia não viola H1–H5. Ela substitui o apagamento irreversível por uma
**computação reversível verificada em tempo de compilação**:

1. A anotação `@reversivel(N)` faz o compilador nativo da Axia (x64/ARM64,
   escrito em Axia) avaliar a função pura em **todos os \(N\) estados** do
   domínio finito e rejeitar a compilação na primeira colisão. Nenhum código
   de runtime é necessário para a garantia: ela é estática e exaustiva.
2. O tipo de operação usado na barreira é a **erosão reversível do registro**:
   com estado \((x, m)\) codificado em \(s = 2x + m\), a transformação
   \[
   F(x,m) = (m,\ x \oplus m)
   \]
   é uma bijeção em \(\{0,1\}^2\) com inversa \(F^{-1}(u,v) = (u\oplus v,\ u)\).
   Em particular \(F(x,0) = (0,x)\): o registro \(x\) é zerado e o bit original
   permanece acessível em \(m\). A entropia conjunta não diminui; o que a
   contabilidade de Landauer cobraria só é devido se \(m\) fosse apagado
   irreversivelmente depois.
3. O programa real `axia/testes/landauer.ax` (registrado na suíte do Core)
   usa `@reversivel(4)` e verifica `inversa(apagar_reversivel, y) == s` para
   os 4 estados. O controle negativo `src/colisao.ax` (apagar sem manter o
   registro) é **rejeitado na compilação** com uma mensagem de colisão.

**Escopo honesto:** o mecanismo **contorna operacionalmente** o custo de
apagamento quando há memória/ancila disponível para reter o registro e
computação reversível (`compute → copy → uncompute`). Se o registro auxiliar
for de fato apagado, o limite \(k_B T \ln 2\) por bit volta a valer. Nenhuma
lei física é violada; o teste `@reversivel` é uma garantia formal de que a
hipótese de não injetividade não se aplica à operação implementada.

## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Enunciado exato, hipóteses, dimensionalidade, mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(\Delta S\), \(Q\ge k_B T\ln 2\), bijeção \(F\), derivada; Z3: injetividade de \(F\), colisão do apagamento, pigeonhole 4→2 |
| L3 | `verify_numeric.py` | mpmath 100 dps por 2 vias; intervalo `mpmath.iv`; \(E(300\,K)\), \(E(298\,K)\), \(T\) para \(2{,}85\times10^{-21}\) J |
| L4 | `verify_adversarial.py` | 1000 mapas aleatórios (seed 20270101), 1000 permutações, enumeração exaustiva de 40.320 permutações de 3 bits e das 16 funções 4→2 |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/landauer.ax` e controle negativo `colisao.ax` rejeitado |
| L6 | `benchmark_axia.py` | Tipo A determinístico: baseline irreversível vs mecanismo Axia, contadores exatos |
| L7 | `verify_regression.py` | Autocompilação determinística do Core + 38 testes de linguagem + validação do ledger |

## Resumo em outros idiomas

- **EN:** Landauer's principle sets \(Q \ge k_B T \ln 2\) for irreversible erasure. Axia changes H2: a compile-time `@reversivel(N)` check proves the reversible erasure map \(F(x,m)=(m, x\oplus m)\) is injective over all states, keeping the bit in memory instead of erasing it. Honest scope: this bypasses irreversible erasure when an ancilla is available; it never violates thermodynamics.
- **简体中文：** 兰道尔原理规定不可逆擦除每比特至少耗散 \(k_B T \ln 2\) 的热量。Axia 改变的是假设 H2：编译期 `@reversivel(N)` 检查在全部状态上证明可逆擦除映射 \(F(x,m)=(m, x\oplus m)\) 是双射，将比特保留在辅助内存中。范围诚实：有辅助位时绕过不可逆擦除，不违反热力学。
- **日本語：** ランダウアーの原理は不可逆消去に \(Q \ge k_B T \ln 2\) を課します。Axia が変えるのは仮定 H2 です。コンパイル時の `@reversivel(N)` 検査が可逆消去写像 \(F(x,m)=(m, x\oplus m)\) の全状態での単射性を証明し、ビットを記憶域に保持します。範囲は正直で、補助記憶がある場合に不可逆消去を回避するもので、熱力学に違反しません。

## Mecanismo de Quebra (Axia real)

Mecanismo de quebra implementado em `src/mecanismo.ax`: porta Toffoli de 3 bits anotada `@reversivel(8)` (involucao sobre os 8 estados). O programa aplica `f`, restaura por `inversa()` e ainda executa `f(f(s)) == s` (compute + uncompute de Bennett) em 8/8 estados: 0 bits apagados contra 24 bits apagados (`8 x 3`) na via irreversivel, que pagaria `24 k_B T ln 2` (~6,89e-20 J a 300 K) contra custo reversivel nulo no limite ideal.
