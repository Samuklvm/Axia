# B-0075 — Penalidade de Coerência em Software Sem Snooping de Hardware em DMA

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Penalidade de Coerência em Software Sem Snooping de Hardware em DMA

### Natureza da afirmação

Sem snooping de hardware, o DMA não observa o cache da CPU: cada região
compartilhada exige manutenção explícita de cache (`clean` antes de o
dispositivo ler e `invalidate` antes de a CPU ler). Se cada escrita fina da CPU
dispara uma manutenção de linha, o custo cresce com o número de escritas
\(W\), não com o número de linhas \(L\). O modelo compara duas políticas:
(i) coerência fina por escrita, \(W\) manutenções; (ii) posse explícita por
época (ownership protocol), acumulando escritas e fazendo uma manutenção por
linha na fronteira de época.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(B_{\text{buf}}\) | tamanho do buffer DMA (65536) | \(\mathbb{N}\) | B |
| \(b_{\ell}\) | linha de cache (64) | \(\mathbb{N}\) | B |
| \(L\) | linhas no buffer \(B_{\text{buf}}/b_{\ell}\) (1024) | \(\mathbb{N}\) | linhas |
| \(W\) | escritas da CPU (4096) | \(\mathbb{N}\) | escritas |
| \(r\) | escritas por linha \(W/L\) (4) | \(\mathbb{N}\) | — |
| \(c_m\) | ciclos de manutenção clean+invalidate (120) | \(\mathbb{N}\) | ciclos |
| \(C_{\text{base}}\) | \(W c_m = 491520\) | \(\mathbb{N}\) | ciclos |
| \(C_{\text{Axia}}\) | \(L c_m = 122880\) | \(\mathbb{N}\) | ciclos |
| \(S\) | ganho \(C_{\text{base}}/C_{\text{Axia}} = r\) (4) | \(\mathbb{R}_{\ge1}\) | — |
| \(a_{\text{base}}, a_{\text{Axia}}\) | ciclos por escrita (120 / 30) | \(\mathbb{R}_{>0}\) | ciclos |

### Equações e cenas exatas

\[
C_{\text{base}} = W c_m, \qquad
C_{\text{Axia}} = L c_m, \qquad
S = \frac{W}{L} = r, \qquad
a_{\text{base}} = c_m, \qquad
a_{\text{Axia}} = \frac{c_m}{r}.
\]

Cena: \(B_{\text{buf}} = 64\) KiB, \(L=1024\) linhas de 64 B, \(W=4096\)
escritas, \(r=4\) escritas por linha, \(c_m=120\) ciclos.
\(C_{\text{base}}=491520\) ciclos; \(C_{\text{Axia}}=122880\) ciclos;
economia de \(368640\) ciclos e \(3072\) manutenções; custo amortizado cai de
120 para 30 ciclos por escrita; ganho \(S=4\times\).

### Hipóteses

- **H1:** cada manutenção de linha (clean+invalidate) tem custo fixo \(c_m\) e
  cobre exatamente uma linha de 64 B; não há snooping de hardware.
- **H2:** no baseline toda escrita é visível ao dispositivo imediatamente e
  portanto exige manutenção; no protocolo de época o dispositivo só lê após o
  fechamento da época, quando todas as linhas sujas são limpas uma vez.
- **H3:** as \(W\) escritas se distribuem uniformemente, \(r\) por linha, e
  todas as linhas são tocadas ao menos uma vez.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo de coerência, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy: \(C_{\text{base}}/C_{\text{Axia}}=W/L=r\); Z3: \(W=4L \Rightarrow C_{\text{base}}=4C_{\text{Axia}}\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via; bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.300 casos aleatórios (\(L, r, c_m\)) e fronteiras \(r=1\) |
| L5 | `verify_axia.py` | `axia/testes/b0075_sw_coherence.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 491.520 → 122.880 ciclos, 4× |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0075_sw_coherence.ax` conta em laço real os ciclos das duas
políticas: `para w em intervalo(0, 4096)` acumula 120 ciclos por escrita
(491520) e `para l em intervalo(0, 1024)` acumula 120 ciclos por linha
(122880). Verifica \(W/L=4\), ganho exato 4×, amortização 120 vs 30 ciclos e
3072 manutenções evitadas, imprime `BITS`, `COERENCIA` e `AXIA-OK`.
`src/mecanismo.ax` repete a contagem em laço com a fronteira de época e afirma
a razão 4×. O código é compilado e executado pelo compilador nativo Axia.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a solução muda o modelo de coerência de memória
compartilhada implícita para posse explícita por época (ownership protocol),
uma mudança de paradigma de representação do compartilhamento. O custo é
honesto: a época introduz latência de fechamento (não modelada aqui como
crédito) e o ganho de 4× vale quando \(r>1\) escritas por linha são acumuladas;
para \(r=1\) não há ganho.
