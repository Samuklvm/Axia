# 06 — Codec Cognitivo Geração 1: Wyner-Ziv Epistêmico, HMC-Q16, GHP-Banach, WZ-ΔΦ e Sheaf-⊢

> **Status:** formalização teórica consolidada (Geração 1) · base para `EXP-007` (GHP-Banach 0-MUL) e `EXP-009` (Sheaf-⊢ + REM-ΔW).
> **Invariante de hardware:** todo operador de inferência/decodificação certificado deve ter **`0` instruções de multiplicação** (`mul/imul/pmul*/vpmul*/vfmadd*`) no assembly AVX2.

## 1. Taxa-Distorção Epistêmica de Wyner-Ziv

Seja $X \in \mathbb{R}^{d}$ o estado latente de um especialista (córtex/atenção) e $Y$ o side-information disponível no decodificador (contexto `Verbatim-Δ` + fatos DBSP `trusted`). Definimos a taxa-distorção epistêmica:

$$
R_{\text{WZ}}(\Delta, \varepsilon) = \min_{p(u|x)} I(X; U \mid Y)
\quad \text{s.t.} \quad
\mathbb{E}\big[\, d_{\Phi}(X, \hat{X}(U,Y)) \,\big] \le \Delta,
\quad
\Pr[\text{alucinação silenciosa}] \le \varepsilon .
$$

A transição de fase observada para orçamentos sub-bit ocorre em **`0,9063 bpw`** (limiar empírico de Wyner-Ziv para representações cognitivas esparsas): acima dele o ganho de compressão satura; abaixo, a distorção geométrica cresce mas permanece controlada por gate $\vdash$.

## 2. HMC-Q16 (Hyperbolic Mixed Codec Q16.16)

Representação inteira fixa Q16.16 (`1 << 16 = 65536`) com:

- **Wavelet inteira reversível 5/3** (lifting de Le Gall): operações apenas de soma/subtração e shifts (`>> 1`), **MUL = 0**; reconstrução bit-exata (`erro = 0`).
- **Canal LF (baixa frequência):** fatoração binária diádica com escalas CSD-2 (`±1` em potências de 2), sem multiplicações.
- **Canal HF (alta frequência):** seleção por sensibilidade $\partial \mathcal{L}/\partial z_i$ (top-$k$ esparso), `FWHT` (`±` apenas) e quantização ternária.

## 3. GHP-Banach (Golay-Haar-Poincaré-Banach)

### 3.1 Wavelet Inteira 5/3 + Joint-ITQ Diádico + FWHT

Para um bloco $x \in \mathbb{Z}^{n}$ (Q16.16), aplica-se:

1. Wavelet 5/3 reversível (LF/HF);
2. No LF: projeção ortogonal diádica (Joint-ITQ) aproximada por matrizes de Householder com coeficientes $\{-1,0,+1\}$ e normalização por potências de 2;
3. No HF: bloco `FWHT` ternário normalizado por $1/\sqrt{d}$ aproximado por deslocamento diádico.

### 3.2 Código Perfeito de Golay Ternário $[11,6,5]_3$

O código de Golay ternário $\mathcal{G}_{11} \subset \mathbb{F}_3^{11}$ tem:

$$
|\mathcal{G}_{11}| = 3^{6} = 729, \qquad d_{\min} = 5, \qquad
\text{tamanho da tabela} = 729 \times 3 \text{ trits} \approx 2{,}14\ \text{KiB} \ (\text{cabe em L1-D}).
$$

Matriz geradora sistemática $G = [I_6 \mid P] \in \mathbb{F}_3^{6 \times 11}$. A decodificação por síndrome é busca exata na tabela de 729 palavras-código (sem multiplicações; apenas somas ternárias e comparações).

### 3.3 Taxa real auditada (incluindo escalas diádicas)

| Variante | bpw real | Observação |
| --- | ---: | --- |
| `GHP-Banach` sem $k_b$ por bloco | **0,457 bpw** | cabeçalho de bloco fixo (6 bits de índice Golay por 11 trits) |
| `GHP-Banach` com $k_b$ de 4 bits | **0,577 bpw** | orçamento inclui seleção esparsa e escalas diádicas |
| Alvo limite (transição) | 0,9063 bpw | fronteira de Wyner-Ziv; GHP fica abaixo |

### 3.4 Certificado de Banach

Para cada camada $i$ quantizada com fator $2^{-k_i}$:

$$
2^{k_i}\,\mathrm{popcount}(W'_i) < 1
\quad\Longrightarrow\quad
\|\Delta h\|_{\infty} \le \lambda \|\Delta h\|_{\infty},\ \lambda < 1,
$$

garantindo contração do atrator mesmo sob compressão sub-1-bit.

## 4. WZ-ΔΦ (Wyner-Ziv com Delta Φ)

O codec não envia o estado $X$; envia apenas a inovação $\Delta X = X - \hat{X}_{\text{pred}}(Y)$ onde $\hat{X}_{\text{pred}}$ é previsão determinística a partir do side-information `trusted`. A distorção epistêmica é medida por:

$$
d_{\Phi}(x,\hat{x}) = \mathbb{1}[\hat{x}\notin \mathcal{E}_{\text{trusted}}]\cdot\infty + \|x-\hat{x}\|_2^2,
$$

isto é, violação de proveniência tem custo infinito (bloqueio `AxiaProvenanceError`/`TaintGuard`); erro numérico é quadrático.

## 5. Sheaf-⊢: Cohomologia 2-ádica + Conformal CoFact + Patches REM-ΔW

### 5.1 Complexo de feixes sobre ciclo de 3 especialistas

Micro-especialistas: $U_0$ (Lógica/DBSP), $U_1$ (Recuperador `Verbatim-Δ`), $U_2$ (Semântica/LLM). Mapas de restrição assinados-permutados $\rho_{ij} \in \{\pm 1\}$-permutações (**MUL = 0**). O 1-cociclo de inconsistência é:

$$
\delta^1(s)_{ij} = s_j - \rho_{ij} s_i \in \mathbb{Z}_{2^b}^{d}.
$$

O laplaciano combinatorial normalizado $L = D - A$ é aplicado por difusão ancorada de Tikhonov em 8 passos diádicos ($\eta = 2^{-3}$) em Q16.16, com âncora nos fatos `trusted` do DBSP:

$$
h^{(t+1)} = h^{(t)} - 2^{-3} L h^{(t)} + 2^{-3}\alpha (h^{(0)} - h^{(t)}), \quad \alpha = 2^{-4}.
$$

### 5.2 Código de barras 2-ádico e alarme precoce

A filtração 2-ádica $H^1_k = \ker \delta^1 / \operatorname{im}\delta^0$ em precisão $2^{-k}$ produz barras de persistência; morte prematura de barras indica contradição/injeção. Telemetria $\epsilon_{\text{xtalk}}$ (energia fora da âncora) atua como alarme precoce com AUROC alvo $\ge 0{,}92$.

### 5.3 Calibração conformal online CoFact

Com $\alpha = 0{,}05$, mantém-se o quantil conformal móvel $q_{1-\alpha}$ dos scores $s_t = 1 - \cos(h_t, h_{\text{trusted}})$; rejeita-se quando $s_t > q_{1-\alpha}$ com cobertura assintótica $\ge 1-\alpha$.

### 5.4 Patches diferenciais ternários REM-ΔW

Cada patch $\Delta W \in \{-1,0,+1\}^{m}$ (`< 5 MB`) atualiza pesos sem armazenar matriz densa. Preservação do Certificado de Banach:

$$
2^{k_i}\,\mathrm{popcount}(W'_i) < 1,\qquad
W'_i = W_i + \Delta W_i .
$$

**Taxa de esquecimento** medida em tarefas de controle deve permanecer **`< 1,5%`** após 5 merges sequenciais.

## 6. Triggers de Refutação (Geração 1)

1. **GHP-Banach:** refutado se `bpw` real (com escalas) $> 0{,}9063$ ou se reconstrução Wavelet 5/3 não for bit-exata (erro $\ne 0$) ou se assembly do kernel contiver $\ge 1$ instrução de multiplicação.
2. **Sheaf-⊢:** refutado se latência por verificação $\ge 10\ \mu s$ em CPU local, ou AUROC de detecção $< 0{,}85$, ou se 5 patches REM-ΔW violarem o Certificado de Banach ou esquecimento $\ge 1{,}5\%$.
3. **Proveniência:** qualquer dado `[untrusted]` que altere estado `trusted` sem `ProvaPortao`/TaintGuard refuta a arquitetura inteira (deve falhar em compilação ou runtime).
