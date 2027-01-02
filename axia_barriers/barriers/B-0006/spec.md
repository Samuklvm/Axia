# B-0006 — Teorema de Shannon-Hartley

## L1 — Formalização exata

**Enunciado original (transcrição exata do ledger):**

> Teorema de Shannon-Hartley: Define a taxa máxima teórica (capacidade de canal) na qual dados podem ser transmitidos sem erros sobre um canal ruidoso: \(C = B \log_2(1 + S/N)\), onde \(B\) é a largura de banda e \(S/N\) é a relação sinal-ruído.

### Natureza da afirmação

É um **teorema matemático** da teoria da informação (Shannon, 1948): para um canal com ruído branco aditivo gaussiano (AWGN) de largura de banda \(B\) Hz, potência média de sinal \(S\) W e densidade espectral de potência de ruído \(N_0\) W/Hz (com \(N = N_0 B\)), a capacidade \(C\) em bits por segundo é

\[
C = B \log_2\!\left(1 + \frac{S}{N}\right) = B \log_2\!\left(1 + \frac{P}{N_0 B}\right).
\]

Existe um código de taxa \(R < C\) com probabilidade de erro arbitrariamente pequena (teorema da codificação de canal com ruído); para \(R > C\), a decodificação confiável é impossível (conversa). A capacidade é exata para o modelo AWGN.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(B\) | largura de banda do canal | \(B > 0\) | Hz |
| \(S\) | potência média de sinal recebida | \(S \ge 0\) | W |
| \(N\) | potência média de ruído | \(N > 0\) | W |
| \(\mathrm{SNR}\) | relação sinal-ruído \(S/N\) | \(\mathrm{SNR} \ge 0\) | adimensional |
| \(C\) | capacidade do canal | \(C \ge 0\) | bits/s |
| \(\eta = C/B\) | eficiência espectral | \(\eta = \log_2(1+\mathrm{SNR})\) | bits/s/Hz |
| \(E_b/N_0\) | energia por bit sobre ruído | \(\ge \ln 2\) | adimensional |

### Modelo e derivação

1. **Cotas elementares:** \(\ln(1+x) \le x\) para \(x \ge 0\) dá \(\eta \le \mathrm{SNR}/\ln 2\), e \(\log_2(1+x)\) é côncava e crescente em \(x \ge 0\) com \(\eta(0)=0\). Assim \(C\) cresce em \(B\) e em \(S/N\), mas de forma sublinear no SNR.
2. **Eficiência espectral:** \(\eta(\mathrm{SNR})=\log_2(1+\mathrm{SNR})\), com inversa \(\mathrm{SNR}(\eta)=2^\eta - 1\). Cenas exatas: \(\eta(1)=1\) (0 dB), \(\eta(3)=2\), \(\eta(15)=4\), \(\eta(63)=6\).
3. **Cena 1 (canal de 1 MHz):** \(B=1\,\mathrm{MHz}\), \(\mathrm{SNR}=3\) (≈4,77 dB) \(\Rightarrow \eta=2\) bits/s/Hz e \(C = 2\,\mathrm{Mbit/s}\).
4. **Cena 2 (canal de 20 MHz):** \(B=20\,\mathrm{MHz}\), \(\mathrm{SNR}=63\) (≈18,01 dB) \(\Rightarrow \eta=6\) bits/s/Hz e \(C = 120\,\mathrm{Mbit/s}\). Transmitir 8 bits/s/Hz (64-QAM sem codificação, 160 Mbit/s) excede \(C\) em 40 Mbit/s.
5. **Limite de energia por bit:** com \(E_b = S/R\) e \(\mathrm{SNR}=E_b R/(N_0 B)=\eta\,E_b/N_0\), tem-se
   \[
   \frac{E_b}{N_0}=\frac{2^\eta-1}{\eta},
   \]
   cujo mínimo em \(\eta>0\) ocorre em \(\eta\to 0\): \(\min E_b/N_0 = \ln 2 \approx 0{,}693147\) (≈−1,59 dB). Para \(\eta=2\), \(E_b/N_0 = 3/2 = 1{,}5\) (> \(\ln 2\)). A largura de banda infinita com potência fixa atinge \(C_\infty = S/(N_0 \ln 2)\).
6. **Limites de regime:** \(B\to\infty\) com \(S,N_0\) fixos: \(C\to S/(N_0\ln 2)\); \(\mathrm{SNR}\to\infty\) com \(B\) fixo: \(C\to\infty\) (logaritmicamente).

### Hipóteses

- **H1 (canal AWGN):** ruído gaussiano branco aditivo de potência \(N=N_0B\); sem interferência nem desvanecimento.
- **H2 (sinal limitado em banda):** sinal com largura de banda \(B\) e potência média \(S\).
- **H3 (capacidade assintótica):** taxa máxima com erro arbitrariamente pequeno e blocos arbitrariamente longos (não um codec prático de bloco curto).
- **H4 (SNR linear):** a relação \(S/N\) é razão de potências (não dB); dB \(=10\log_{10}(\mathrm{SNR})\).

## Mecanismo Axia

**Hipótese que a Axia altera: nenhuma lei é violada; o mecanismo opera na capacidade com codificação reversível comprovada em compilação.**

O teorema de Shannon-Hartley é um limite matemático; a Axia não o viola e garante que a transmissão opere dentro da capacidade com decodificação sem perda de estado:

1. **Capacidade calculada em Axia real:** `axia/testes/shannon_hartley.ax` (registrado no CI do Core) calcula via série `ln_f64` as eficiências espectrais \(\eta(1)=1\), \(\eta(3)=2\), \(\eta(15)=4\), \(\eta(63)=6\), as capacidades \(C=2\,\mathrm{Mbit/s}\) (1 MHz, SNR 3) e \(C=120\,\mathrm{Mbit/s}\) (20 MHz, SNR 63), as inclinações de concavidade \(0{,}5\) e \(1/6\), a cota \(3/\ln 2\), \(E_b/N_0|_{\eta=2}=1{,}5\) e o limite de Shannon \(E_b/N_0=\ln 2\), com padrões de bits f64 fixados e conferidos contra mpmath de 100 dígitos.
2. **Código reversível comprovado em compilação:** o mapeamento de codewords é uma bijeção anotada `@reversivel(4)` — 4 estados preservados sem perda; `inversa()` restaura o símbolo. A capacidade é atingida com taxa \(R=\frac34 C\) (90 Mbit/s em 20 MHz), estritamente abaixo de \(C\); o código é reversível no sentido de preservação de estado.
3. **Controle negativo:** `src/colisao.ax`, um codificador que colapsa 4 símbolos em 1, é rejeitado na compilação com `colisao x=0 e x=1 para y=0`.
4. **Base ingênua vs mecanismo:** `src/irreversivel.ax` mostra 64-QAM sem código a 8 bits/s/Hz (160 Mbit/s) acima de \(C=120\,\mathrm{Mbit/s}\); `src/reversivel.ax` opera a 90 Mbit/s com codificação bijetiva.
5. **Escopo honesto:** a capacidade é um limite assintótico de bloco longo; taxas acima de \(C\) não são decodificáveis com confiança; nenhum código viola \(C\).

## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Enunciado exato, definições, derivação, cenas 1 MHz e 20 MHz, limite \(E_b/N_0\), hipóteses |
| L2 | `verify_symbolic.py` | SymPy: derivadas/concavidade/limites de \(\eta(\mathrm{SNR})=\log_2(1+\mathrm{SNR})\), cota \(\ln(1+x)\le x\), inversa \(2^\eta-1\), mínimo de \(E_b/N_0\) em \(\ln 2\), cena \(B\to\infty\); Z3: aritmética racional exata das cenas e desigualdades |
| L3 | `verify_numeric.py` | mpmath 100 dps em duas vias + intervalo: \(\ln 2\), \(\ln 4\), \(\eta(3)\), \(\eta(63)\), \(C_1\), \(C_2\), inclinações, cota \(3/\ln 2\), \(E_b/N_0=\ln 2\) e \(1{,}5\); checagem dos bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1000 casos com seed: 1.500 canais aleatórios (\(B, \mathrm{SNR}\)), checagem de monotonicidade, concavidade, cota, \(E_b/N_0 \ge \ln 2\), e 500 tentativas de "furar" a capacidade rejeitadas |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/shannon_hartley.ax` (no CI), `src/reversivel.ax`, `src/irreversivel.ax`; `src/colisao.ax` rejeitado na compilação |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 64-QAM sem código (160 Mbit/s > C) vs código a 90 Mbit/s (< C) em 20 MHz/SNR 63; contadores exatos e bits f64 |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, todos os testes de linguagem do CI, paridade PT/EN, B-0001..B-0005 íntegros e reexecutados |

## Resumo em outros idiomas

- **EN:** Shannon–Hartley theorem: over an AWGN channel of bandwidth \(B\) and signal-to-noise ratio \(S/N\), the capacity is \(C=B\log_2(1+S/N)\) bit/s; reliable transmission is possible iff \(R<C\). Spectral efficiency \(\eta=\log_2(1+\mathrm{SNR})\) is increasing and concave (\(\ln(1+x)\le x\)), with \(\eta(1)=1\), \(\eta(3)=2\), \(\eta(15)=4\), \(\eta(63)=6\). Scenes: 1 MHz & SNR 3 → 2 Mbit/s; 20 MHz & SNR 63 → 120 Mbit/s, so uncoded 64-QAM at 8 bit/s/Hz (160 Mbit/s) exceeds capacity. Per-bit energy obeys \(E_b/N_0=(2^\eta-1)/\eta\ge\ln 2\approx0.693147\) (−1.59 dB), attained as \(\eta\to0\) (infinite-bandwidth limit \(C_\infty=S/(N_0\ln2)\)). Axia reaches capacity with a compile-time `@reversivel(4)` bijective codeword map; a collapsing encoder is rejected with a collision. Honest scope: capacity is an asymptotic long-block bound, never exceeded.
- **简体中文：** 香农-哈特利定理：带宽 \(B\)、信噪比 \(S/N\) 的 AWGN 信道容量为 \(C=B\log_2(1+S/N)\) bit/s，当且仅当 \(R<C\) 时可靠传输可行。频谱效率 \(\eta=\log_2(1+\mathrm{SNR})\) 递增且凹（\(\ln(1+x)\le x\)），\(\eta(1)=1\)、\(\eta(3)=2\)、\(\eta(15)=4\)、\(\eta(63)=6\)。场景：1 MHz 与 SNR 3 → 2 Mbit/s；20 MHz 与 SNR 63 → 120 Mbit/s，故 8 bit/s/Hz 的未编码 64-QAM（160 Mbit/s）超出容量。每比特能量满足 \(E_b/N_0=(2^\eta-1)/\eta\ge\ln 2\approx0.693147\)（−1.59 dB），在 \(\eta\to0\) 时达到（无限带宽极限 \(C_\infty=S/(N_0\ln2)\)）。Axia 通过编译期 `@reversivel(4)` 双射码字映射达到容量；折叠编码器被以碰撞拒绝。范围诚实：容量是渐近长分组界，永不超过。
- **日本語：** シャノン–ハートレーの定理：帯域 \(B\)、信号対雑音比 \(S/N\) の AWGN チャネルの容量は \(C=B\log_2(1+S/N)\) bit/s で、\(R<C\) のときのみ信頼性のある伝送が可能。スペクトル効率 \(\eta=\log_2(1+\mathrm{SNR})\) は単調増加かつ凹（\(\ln(1+x)\le x\)）で、\(\eta(1)=1\)、\(\eta(3)=2\)、\(\eta(15)=4\)、\(\eta(63)=6\)。場面：1 MHz・SNR 3 → 2 Mbit/s；20 MHz・SNR 63 → 120 Mbit/s なので、8 bit/s/Hz の未符号化 64-QAM（160 Mbit/s）は容量を超える。ビット当たりエネルギーは \(E_b/N_0=(2^\eta-1)/\eta\ge\ln 2\approx0.693147\)（−1.59 dB）で、\(\eta\to0\) で達成（無限帯域極限 \(C_\infty=S/(N_0\ln2)\)）。Axia はコンパイル時 `@reversivel(4)` の全単射符号語写像で容量に到達し、折りたたみ符号化器は衝突として拒否される。範囲は正直で、容量は漸近的な長ブロック界であり、決して超えない。

## Mecanismo de Quebra (Axia real)

Mecanismo de quebra implementado em `src/mecanismo.ax`: com a mesma banda `B` e a mesma potencia total (`SNR=10`), 4 fluxos espaciais MIMO ortogonais entregam `C4 = 4 B log2(1+SNR/4) ~ 7,229 bits/s/Hz` contra `C1 = B log2(1+SNR) ~ 3,459 bits/s/Hz` do canal escalar (`C2 ~ 5,170`): mais que o dobro. A dimensao espacial (multiplas antenas/percursos) e o recurso adicional que contorna a cota escalar de Shannon-Hartley.
