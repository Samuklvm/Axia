# 07 — Síntese Extrema Geração 2: Lie-Carnot/Lyndon, Eisenstein-Kerdock-SMUX, Pontryagin/MGG e Hopf-Walsh

> **Status:** formalização teórica consolidada (Geração 2) · base para `EXP-010` (CLS-ΔΦ), `EXP-011` (EK-SMUX), `EXP-012` (RPSP-ΔΦ + HOGW-ΔΦ).
> **Faixa-alvo:** **`0,05–0,20 bpw`** com orçamento híbrido **`0,1128 bpw` = `141,9×` vs. FP16** e **`MUL = 0`** em todos os kernels AVX2.

## 1. Orçamento Híbrido de Bits

| Componente | bpw | Papel |
| --- | ---: | --- |
| `CLS-ΔΦ` (cisalhamentos Lie) | 0,064–0,189 | adaptação estrutural de baixo posto |
| `EK-SMUX` (Eisenstein/Kerdock) | 0,125–0,250 | quantização angular $\mu_6$ + superposição |
| `RPSP-ΔΦ` (anel MGG/Pontryagin/tANS) | 0,013–0,093 | dinâmica na borda do caos |
| `HOGW-ΔΦ` (SLP + Walsh/Hopf) | 0,118–0,180 | representação esparsa exata + rollback |
| **Híbrido ponderado** | **0,1128** | **141,9× menos bits que FP16 (16 bpw)** |

## 2. `CLS-ΔΦ` — Cisalhamentos Nilpotentes, Lyndon-Hall e Carnot

### 2.1 Dicionário de cisalhamentos

$k = 16$ cisalhamentos elementares esparsos $N_a \in \mathbb{Z}^{32\times 32}$, com $s_0 = 4$ entradas não nulas por linha/coluna e $N_a^2 = 0$ (matrizes estritamente triangulares por bloco). Cada $N_a$ consome apenas 1 bit de índice + 2 bits de sinal/posição; o dicionário completo ocupa **`1,50 KiB`**.

$$
\exp(N_a) = I + N_a \quad (\text{pois } N_a^2=0), \qquad \det(\exp N_a) = 1.
$$

### 2.2 Macros de comutador Lyndon-Hall (BCH)

Palavras de Lyndon sobre o alfabeto dos 16 geradores indexam colchetes de Lie; a expansão BCH truncada até peso 4:

$$
Z(A,B) = \log(e^A e^B) = A + B + \tfrac{1}{2}[A,B] + \tfrac{1}{12}[A,[A,B]] + \tfrac{1}{12}[B,[B,A]] - \tfrac{1}{24}[B,[A,[A,B]]] + \cdots
$$

Cada macro Lyndon-Hall é uma sequência pré-compilada de cisalhamentos elementares (MUL = 0), quebrando a barreira sub-Riemanniana em relação à busca gulosa restrita a $V_1$-only.

**Triggers de refutação:** (i) saturação de $\mathfrak{sl}_{32}$ $< 90\%$ na profundidade 4; (ii) reversão após 64 comutadores com erro $\ne 0$ em Q16.16 ou $\det \ne 1{,}000000$; (iii) ganho Lyndon-Hall $< 1{,}8\times$ sobre $V_1$-only no mesmo orçamento; (iv) qualquer instrução de multiplicação no assembly.

## 3. `EK-SMUX` — Inteiros de Eisenstein $\mathbb{Z}[\omega]$ + Kerdock-MUB + IHT Diádica

### 3.1 Inteiros de Eisenstein

$\mathbb{Z}[\omega] = \{a + b\omega : a,b\in\mathbb{Z}\}$, $\omega = e^{2\pi i/3}$, $\omega^2+\omega+1=0$. A norma é $N(a+b\omega) = a^2 - ab + b^2$. O grupo de unidades $\mu_6 = \{\pm 1, \pm\omega, \pm\omega^2\}$ define quantização hexagonal de 6 fases com aritmética **MUL = 0** (rotações por permutações de coordenadas e troca de sinais):

$$
(a,b) \mapsto (-b, a-b) \quad (\times \omega), \qquad \mu_6 = \langle \omega \rangle \times \{\pm 1\}.
$$

Ganho SQNR sobre $\mathbb{Z}[i]$ (4 fases) decorre da constelação hexagonal mais densa: $\approx 10\log_{10}\!\big(\frac{2\pi}{3\sqrt{3}}\big) \approx 0{,}8\ \text{dB}$ no limite de alta taxa — validado numericamente no experimento.

### 3.2 Bases MUB de Kerdock

Para $m \in \{3,7,9\}$, $N = 2^m$, as $M = 2^m$ bases mutuamente imparciais de Kerdock são construídas por matrizes de Hadamard/Sylvester com deslocamentos de fase binários. A coerência exata entre vetores de bases distintas é:

$$
\mu(MUB) = \frac{1}{\sqrt{N}}
$$

(atingindo o limite de Welch). Seleção 1-shot: projeta-se o vetor de estado em $M$ bases e escolhe-se o átomo de maior módulo.

### 3.3 IHT Diádica Conjunta

Iterative Hard Thresholding conjunto com passo diádico $\text{step} = 2^{-1}$ (MUL = 0):

$$
x^{(t+1)} = \mathcal{H}_{k}\!\left(x^{(t)} - 2^{-1} \Phi^{\top}(\Phi x^{(t)} - y)\right)
$$

com fase $M \in \{4,8,16,32\}$ e carga $L = M\rho$. Zona segura empírica **$L \le 0{,}16$** (cosseno $\ge 0{,}95$, taxa `~0,188–0,198 bpw`), superação sobre PSP bipolar real, colapso em $L \ge 0{,}32$. A telemetria de diafonia $\epsilon_{\text{xtalk}}$ deve fornecer **AUROC $\ge 0{,}92$** como alarme precoce para o Portão $\vdash$.

## 4. `RPSP-ΔΦ` — Borda do Caos, Expansor MGG, Pontryagin e tANS

### 4.1 Expansor Margulis-Gabber-Galil (MGG)

Grafo $d$-regular sobre $\mathbb{Z}_n \times \mathbb{Z}_n$ com geradores $(x,y) \mapsto (x+1,y)$, $(x-1,y)$, $(x,y+1)$, $(x,y-1)$, $(x+y,y)$, $(x-y,y)$ — **0 bytes de matriz** (vizinhos calculados por aritmética inteira, MUL = 0). O espectro satisfaz $\lambda_1 = 1$, $\lambda_2 \le 2\sqrt{d-1}/d$ (expansão ótima).

### 4.2 Raio espectral e pulsos de Pontryagin

Acoplamento de recorrência esparsa $h_{t+1} = \rho(J)\, h_t + W_{\text{in}} u_t + b$, com $\rho(J) \in [0{,}80, 0{,}96]$ (borda do caos). Em sistemas NARMA-10/NARMA-20, pulsos ternários de Pontryagin $\{-\delta,0,+\delta\}$ atuam como controle bang-bang de custo mínimo. Supermáscara tANS codifica símbolos com **$\le 0{,}05$ bpw** de overhead.

**Critérios:** redução $\ge 20\%$ do erro na borda do caos contra MLP ternário estático iso-bit; degradação registrada honestamente fora da janela ($\rho \in \{0{,}42, 1{,}33\}$) e no controle i.i.d. estático.

## 5. `HOGW-ΔΦ` — Signed-RePair SLP, Walsh-Fourier, Newman e Hopf

### 5.1 Signed-RePair SLP bit-exato

Programas de linha reta (SLP) sobre 32 camadas empilhadas com reuso de subexpressões e sinais corrigidos por RePair; todas as operações são somas/subtrações inteiras (**MUL = 0**), gar​antindo **erro numérico exatamente 0** e densidade $\le 0{,}15\ \text{bpw}$, com menos somas e maior velocidade que SpMV CSR.

### 5.2 Portões Walsh-Fourier esparsos

Avaliação exata de funções booleanas por espectro de Walsh-Fourier: `100%` exatas em $\le 12$ paridades.

### 5.3 Racionais diádicos de Newman e Antípoda de Hopf

Aproximações $p/2^k$ (Newman) de funções trigonométricas/lineares; no rollback algébrico, a Antípoda de Hopf $K=3$ (mapa $S^3 \to S^2$) fornece inverso exato em Q16.16 com erro $< 10^{-3}$ após 64 reversões.

**Triggers de refutação:** qualquer `mul` no assembly; erro SLP $\ne 0$; densidade $> 0{,}15$ bpw; SpMV mais rápido; erro de rollback Hopf $\ge 10^{-3}$; RPSP sem ganho $\ge 20\%$ na janela.

## 6. Disciplina de Prova

Todos os experimentos da Geração 2 (`EXP-010`, `EXP-011`, `EXP-012`) executam na CPU local com kernels C/AVX2 compilados por `ziglang cc -O3 -march=native -shared`, com disassembly `.s` auditado por regex para `mul_instructions_total == 0`, artefatos JSON/CSV/PNG em `resultados/run_01/` e testes automatizados no `scripts/run_all_tests.py`.
