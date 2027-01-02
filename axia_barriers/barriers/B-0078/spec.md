# B-0078 — Teto de Capacidade de SRAM Scratchpad / TCM em NPUs e DSPs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Teto de Capacidade de SRAM Scratchpad / TCM em NPUs e DSPs

### Natureza da afirmação

NPUs e DSPs têm SRAM local (scratchpad/TCM) de capacidade \(S\) (64 KiB) e
acessam a DRAM por DMA. Uma multiplicação de matrizes \(n\times n\) sem
tiling relê A e B da DRAM a cada MAC: tráfego \(2en^3\). Com tiling de blocos
\(T\times T\) cujos tiles ocupam \(2eT^2\) bytes e cabem em \(S\), cada tile é
reutilizado \(T\) vezes: o tráfego cai para \(2en^3/T\). O teto real é a
capacidade: \(2eT^2 \le S \Rightarrow T \le T_{\max} = \lfloor\sqrt{S/(2e)}\rfloor\).
A barreira é a capacidade da SRAM; a solução muda a representação de execução
para tiles que caibam no teto.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(n\) | dimensão das matrizes (256) | \(\mathbb{N}\) | elementos |
| \(e\) | bytes por elemento f32 (4) | \(\mathbb{N}_{>0}\) | B |
| \(S\) | capacidade do scratchpad/TCM (65536) | \(\mathbb{N}_{>0}\) | B |
| \(T\) | aresta do tile (64) | \(\mathbb{N}_{>0}\) | elementos |
| \(T_{\max}\) | teto de tile \(\lfloor\sqrt{S/(2e)}\rfloor = 90\) | \(\mathbb{N}\) | elementos |
| \(W_{\text{ws}}\) | working set tiled \(2eT^2 = 32768\) | \(\mathbb{N}\) | B |
| \(V_{\text{naive}}\) | tráfego sem tiling \(2en^3 = 134217728\) | \(\mathbb{N}\) | B |
| \(V_{\text{tiled}}\) | tráfego tiled \(= V_{\text{naive}}/T = 2097152\) | \(\mathbb{N}\) | B |
| \(I_A\) | intensidade aritmética (FLOP/B) | \(\mathbb{R}_{>0}\) | FLOP/B |
| \(S_v\) | ganho \(V_{\text{naive}}/V_{\text{tiled}} = T = 64\) | \(\mathbb{R}\) | — |

### Equações e cenas exatas

\[
T_{\max} = \left\lfloor\sqrt{\frac{65536}{2\cdot4}}\right\rfloor
= \lfloor\sqrt{8192}\rfloor = 90,\qquad
V_{\text{naive}} = 2en^3,\qquad
V_{\text{tiled}} = \left(\frac{n}{T}\right)^3 2T^2e = \frac{V_{\text{naive}}}{T}.
\]

Cena: \(n=256\), \(e=4\), \(S=65536\). Matrizes completas ocupam
\(2e n^2 = 524288\) B (512 KiB) \(> 64\) KiB. Teto: \(2\cdot90^2\cdot4 = 64800
\le 65536 < 2\cdot91^2\cdot4 = 66248\). Com \(T=64\):
\(W_{\text{ws}}=32768\) B (metade do scratchpad), \(T\le T_{\max}\);
\(V_{\text{naive}}=134217728\) B; \(V_{\text{tiled}}=2097152\) B;
\(S_v=64\times\). Intensidade aritmética sobe de \(0{,}25\) para
\(16\) FLOP/B.

### Hipóteses

- **H1:** o custo dominante é o tráfego DRAM→scratchpad; cada tile carregado
  serve \(T\) reutilizações antes de ser descartado.
- **H2:** \(T\) divide \(n\) e o working set de um tile de A mais um tile de B
  é \(2eT^2\), sem dupla bufferização contabilizada.
- **H3:** a capacidade \(S\) é um teto físico rígido: \(T > T_{\max}\) não cabe
  no scratchpad e não é usado.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo de tiling, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy: \(V_{\text{tiled}}=V_{\text{naive}}/T\), \(I_A=T/e\); Z3: \(T_{\max}=90\) e \(T=64\le T_{\max}\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via; bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.300 casos aleatórios \(n,T,e,S\) e fronteiras \(T=T_{\max}\) |
| L5 | `verify_axia.py` | `axia/testes/b0078_scratchpad_ceiling.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 128 MiB → 2 MiB, 64× |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0078_scratchpad_ceiling.ax` calcula em laço o teto inteiro
\(T_{\max}\) (`enquanto 2*(t+1)^2*4 <= 65536`) obtendo 90; conta o tráfego
tiled com três laços aninhados sobre \(4\times4\times4\) tiles (cada bloco
contribui \(2\cdot64^2\cdot4=32768\) B, total 2.097.152 B) e compara com
\(2\cdot4\cdot256^3=134.217.728\) B. Afirma que 512 KiB não cabe, que 32 KiB
cabem, que \(T=64 \le 90\) e que \(V_{\text{naive}}=64\,V_{\text{tiled}}\),
imprimindo `BITS`, `SCRATCHPAD` e `AXIA-OK`. `src/mecanismo.ax` repete a
contagem por laço e o cálculo do teto. Compilado e executado pelo Axia nativo.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a representação de execução muda de streaming
linear sobre matrizes completas para tiling orientado ao scratchpad, com o
teto de capacidade explicitamente calculado e respeitado (\(T=64\le T_{\max}=90\);
\(T=91\) não cabe). O ganho de 64× é de tráfego DRAM, não de FLOPs; o custo de
computo permanece \(2n^3\) e a capacidade de 64 KiB não é aumentada.
