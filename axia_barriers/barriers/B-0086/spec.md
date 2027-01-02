# B-0086 — Custo de Conversão de Espaço de Cor YUV-para-RGB em CPU

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Custo de Conversão de Espaço de Cor YUV-para-RGB em CPU

### Natureza da afirmação

Para um quadro com \(N_{px}\) pixels, o formato YUV420p ocupa
\(\tfrac{3}{2}N_{px}\) bytes (um plano Y mais dois planos de croma
subamostrados 2×2) e o RGB24 ocupa \(3N_{px}\) bytes, o dobro. A conversão
consome \(c\) ciclos por pixel; a \(f\) Hz, o tempo e a taxa são

\[
C = N_{px}\,c, \qquad
t = \frac{C}{f} = \frac{N_{px}\,c}{f}, \qquad
\text{fps} = \frac{f}{N_{px}\,c}.
\]

A taxa é inversamente proporcional a \(c\), de modo que trocar o caminho
escalar em ponto flutuante (\(c_f=12\) ciclos/px) por inteiro fixo BT.601
(\(c_i=1{,}5\) ciclos/px) multiplica a taxa por

\[
G = \frac{\text{fps}(c_i)}{\text{fps}(c_f)} = \frac{c_f}{c_i} = \frac{12}{1{,}5} = 8.
\]

O orçamento de ciclos por pixel para 60 fps é
\(c^* = f/(60\,N_{px})\); \(\text{fps}\ge60 \iff c\le c^*\). No cenário
4K, \(N_{px}=3840\times2160=8{,}294{,}400\), \(f=2{,}5\) GHz e
\(c^* = 2{,}5\times10^9/(60\times8{,}294{,}400) = 625\,000/124\,416
\approx5{,}0235\) ciclos/px. O caminho float (\(c_f=12\)) gera
\(99{,}532{,}800\) ciclos, \(t_f=0{,}03981312\) s (39,81312 ms) e
\(25{,}1173\) fps — abaixo de 60. O caminho inteiro fixo (\(c_i=1{,}5\))
gera \(12{,}441{,}600\) ciclos, \(t_i=0{,}00497664\) s (4,97664 ms) e
\(200{,}9388\) fps — acima de 60, com ganho de \(8\times\). Em bytes,
YUV420p tem 12 441 600 B e RGB24 tem 24 883 200 B por quadro 4K.

A conversão BT.601 limitada em ponto fixo Q8 usada no mecanismo é

\[
R = \mathrm{clip}_{0..255}\!\left(\left\lfloor
\frac{298(Y-16) + 409(C_r-128) + 128}{256}\right\rfloor\right),
\]

com coeficientes análogos para \(G\) (298, -100, -208) e \(B\)
(298, 516), todos com arredondamento \(+128\) e saturação em \([0,255]\).
Para cinza \(Y=128,U=V=128\), obtém-se \(R=G=B=130\); para \(Y=200\),
\(R=G=B=214\); e a soma de \(R\) para \(Y=128\ldots143\) é 2227,
fixando o caminho inteiro exato.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N_{px}=8\,294\,400\) | pixels do quadro 4K (3840×2160) | \(\mathbb{N}_{>0}\) | px |
| \(B_{\text{YUV}}=\tfrac{3}{2}N_{px}\) | bytes YUV420p (12.441.600) | \(\mathbb{N}_{>0}\) | B |
| \(B_{\text{RGB}}=3N_{px}\) | bytes RGB24 (24.883.200) | \(\mathbb{N}_{>0}\) | B |
| \(f=2{,}5\times10^9\) | frequência da CPU | \(\mathbb{R}_{>0}\) | Hz |
| \(c_f=12\) | ciclos/px do caminho float escalar | \(\mathbb{R}_{>0}\) | ciclos/px |
| \(c_i=1{,}5\) | ciclos/px do inteiro fixo BT.601 4-wide | \(\mathbb{R}_{>0}\) | ciclos/px |
| \(C_f=N_{px}c_f\) | ciclos float (99.532.800) | \(\mathbb{N}_{>0}\) | ciclos |
| \(C_i=N_{px}c_i\) | ciclos inteiros (12.441.600) | \(\mathbb{N}_{>0}\) | ciclos |
| \(t_f=C_f/f\) | tempo float (39,81312 ms) | \(\mathbb{R}_{>0}\) | s |
| \(t_i=C_i/f\) | tempo inteiro (4,97664 ms) | \(\mathbb{R}_{>0}\) | s |
| \(\text{fps}_f,\text{fps}_i\) | taxas (25,117 / 200,939 fps) | \(\mathbb{R}_{>0}\) | 1/s |
| \(G=c_f/c_i\) | ganho de ciclos (8) | \(\mathbb{R}_{>1}\) | — |
| \(c^*=f/(60N_{px})\) | orçamento de 60 fps (5,0235) | \(\mathbb{R}_{>0}\) | ciclos/px |
| \(Y,U,V\) | amostras de entrada BT.601 (0..255) | \(\mathbb{N}\) | — |

### Hipóteses

- **H1:** o quadro é 4K progressivo \(3840\times2160\), YUV420p na
  entrada e RGB24 na saída, com \(1{,}5\) B/px e \(3\) B/px
  respectivamente.
- **H2:** o custo é limitado por ciclos de CPU a 2,5 GHz; o caminho float
  escalar gasta 12 ciclos/px e o caminho inteiro fixo 4-wide (BT.601 Q8)
  gasta 1,5 ciclos/px, com saturação e arredondamento exatos.
- **H3:** não há GPU, SIMD de ponto flutuante ou outro acelerador no
  cenário; banda de memória não é o gargalo modelado.
- **H4:** o alvo é 60 fps e o modelo é determinístico, com contadores
  inteiros exatos para pixels, ciclos e amostras.

### Cenas exatas

1. **Float escalar:** 99 532 800 ciclos, 39,81312 ms, 25,1173 fps
   (< 60); orçamento de 60 fps é 5,0235 ciclos/px, abaixo de 12.
2. **Inteiro fixo BT.601:** 12 441 600 ciclos, 4,97664 ms, 200,9388 fps
   (≥ 60), ganho de 8×; cabe no orçamento de 5,0235 ciclos/px.
3. **Amostras fixas:** \(Y=128\Rightarrow R=G=B=130\);
   \(Y=200\Rightarrow R=G=B=214\); soma \(R(Y=128..143)=2227\).
4. **Bytes:** YUV420p 12,4416 MB vs RGB24 24,8832 MB (2×).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: ciclos, fps, ganho \(c_f/c_i=8\), orçamento \(c^*\), \(\text{fps}\ge60\iff c\le c^*\), aritmética BT.601 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios de resolução/ciclos/clock, equivalência do limiar e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0086_yuv_rgb_cpu.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: laço de 2160 linhas, contadores de ciclos, conversor BT.601 real e bits fixados, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia real `axia/testes/b0086_yuv_rgb_cpu.ax` soma em laço as 2160
linhas de 3840 pixels (`px == 8294400`), calcula os bytes YUV/RGB, os
ciclos dos dois caminhos, tempos, fps e orçamento de 60 fps, e afirma que
o float fica abaixo de 60 enquanto o inteiro fixo ultrapassa 60 com ganho
8×. Implementa `converter_fixo(y, u, v)` com coeficientes BT.601 Q8
(298, 409, 100, 208, 516), arredondamento `+128`, divisão inteira por 256
e clamps em 0..255, devolvendo o pixel empacotado; verifica cinza 130,
cinza 214 e a soma 2227 em 16 amostras, além de fixar os bits f64 na linha
`BITS`. O `src/mecanismo.ax` reimplementa o mesmo conversor e laço de
amostras, calcula `ciclos_fixo`, `t_fixo`, `fps_fixo`, o ganho e a soma
2227, afirma os invariantes e imprime os bits do ganho, fps fixo, ciclos
fixos e o inteiro 2227 na linha `MECANISMO`.

### Classificação honesta

`VERIFIED_BROKEN`: a conversão escalar em float não atinge 60 fps em 4K
(25,12 fps a 2,5 GHz), mas o caminho inteiro fixo BT.601 4-wide reduz o
custo de 12 para 1,5 ciclos/px e quebra a parede (200,94 fps, ganho 8×
medido em contadores exatos). O custo físico não desaparece: cada quadro
ainda exige 12,44 M de ciclos de conversão, 24,88 MB de saída RGB e o
orçamento de 5,02 ciclos/px para 60 fps permanece explícito.
