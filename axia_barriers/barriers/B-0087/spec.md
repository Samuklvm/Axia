# B-0087 — Gargalo de Escalonamento HiDPI e Blitting 4K em iGPUs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Gargalo de Escalonamento HiDPI e Blitting 4K em iGPUs

### Natureza da afirmação

Compor uma origem de \(S\) bytes para um framebuffer 4K de saída
\(O=4S\) bytes (escala 2× em cada eixo, RGBA8) pode ser feito em dois
passes — escalar para um FBO intermediário do tamanho da saída e depois
compor no framebuffer — ou num único passe direto. O tráfego de memória por
quadro é

\[
T_{2} = S + 3O = 13S, \qquad
T_{1} = S + O = 5S,
\]

porque o caminho em dois passes lê a origem, escreve o intermediário, lê o
intermediário e escreve a saída final (\(S + O + O + O\)), enquanto o passe
único lê a origem e escreve a saída (\(S + O\)). O ganho de tráfego é

\[
G = \frac{T_2}{T_1} = \frac{13}{5} = 2{,}6.
\]

Com banda de memória acessível \(B\), as taxas são
\(\text{fps}_1 = B/T_1\) e \(\text{fps}_2 = B/T_2\). A 60 fps a demanda de
banda é \(60T_2\) para dois passes e \(60T_1\) para um passe:
\(\text{fps}_k\ge60 \iff B\ge60T_k\). Assim, para
\(60T_1 < B < 60T_2\), o passe único atinge 60 fps e o caminho de dois
passes não.

No cenário exato, a origem é 1080p RGBA8:
\(S = 1920\times1080\times4 = 8{,}294{,}400\) B (8,2944 MB); a saída 4K
RGBA8 é \(O = 3840\times2160\times4 = 33{,}177{,}600\) B (33,1776 MB),
exatamente \(4S\). Logo \(T_2 = 8{,}294{,}400 + 3\times33{,}177{,}600 =
107{,}827{,}200\) B/quadro (107,8272 MB) e
\(T_1 = 8{,}294{,}400 + 33{,}177{,}600 = 41{,}472{,}000\) B/quadro
(41,472 MB). A 60 fps, o caminho de dois passes exige
\(60T_2 = 6{,}469{,}632{,}000\) B/s = 6,469632 GB/s, acima da banda de
iGPU entry \(B = 6{,}4\) GB/s, enquanto o passe único exige
\(60T_1 = 2{,}488{,}320{,}000\) B/s = 2,48832 GB/s, com folga. A 6,4 GB/s:
\(\text{fps}_2 = 6{,}4\times10^9/107{,}827{,}200 = 62500/1053 \approx
59{,}3542\) (abaixo de 60) e
\(\text{fps}_1 = 6{,}4\times10^9/41{,}472{,}000 = 12500/81 \approx
154{,}3210\) (acima de 60). O framebuffer 4K cobre-se com
\(\lceil3840/64\rceil\times\lceil2160/64\rceil = 60\times34 = 2040\)
tiles de \(64\times64\) (8 355 840 pixels \(\ge 8{,}294{,}400\)).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S=8{,}294{,}400\) | bytes da origem 1080p RGBA8 | \(\mathbb{N}_{>0}\) | B |
| \(O=4S=33{,}177{,}600\) | bytes da saída 4K RGBA8 | \(\mathbb{N}_{>0}\) | B |
| \(T_2=S+3O=107{,}827{,}200\) | tráfego por quadro em 2 passes | \(\mathbb{N}_{>0}\) | B |
| \(T_1=S+O=41{,}472{,}000\) | tráfego por quadro em 1 passe | \(\mathbb{N}_{>0}\) | B |
| \(B=6{,}4\times10^9\) | banda acessível da iGPU | \(\mathbb{R}_{>0}\) | B/s |
| \(60T_2=6{,}469632\times10^9\) | demanda de 2 passes a 60 fps | \(\mathbb{R}_{>0}\) | B/s |
| \(60T_1=2{,}48832\times10^9\) | demanda de 1 passe a 60 fps | \(\mathbb{R}_{>0}\) | B/s |
| \(\text{fps}_2=B/T_2\) | taxa com 2 passes (59,3542) | \(\mathbb{R}_{>0}\) | 1/s |
| \(\text{fps}_1=B/T_1\) | taxa com 1 passe (154,3210) | \(\mathbb{R}_{>0}\) | 1/s |
| \(G=T_2/T_1\) | ganho de tráfego (13/5 = 2,6) | \(\mathbb{R}_{>1}\) | — |
| \(N_{\text{tiles}}=2040\) | tiles \(64\times64\) em 4K (60×34) | \(\mathbb{N}_{>0}\) | — |

### Hipóteses

- **H1:** a origem é um quadro 1080p RGBA8 (4 B/px) e o destino é um
  framebuffer 4K RGBA8, escala 2× em cada eixo, portanto \(O=4S\).
- **H2:** o caminho em dois passes grava um FBO intermediário do tamanho
  da saída e o relê antes de compor a saída final, resultando em
  \(S+O+O+O\) bytes; o passe único faz escala bilinear diretamente para a
  saída, \(S+O\) bytes.
- **H3:** a banda de memória acessível da iGPU entry é \(B=6{,}4\) GB/s e
  o custo é limitado por tráfego, sem overhead de shader ou fill-rate
  separado; o alvo é 60 fps.
- **H4:** o modelo é determinístico e usa contadores exatos de linhas,
  pixels e bytes.

### Cenas exatas

1. **Dois passes (baseline):** \(T_2=107{,}827{,}200\) B/quadro,
   \(60T_2=6{,}469632\) GB/s \(>6{,}4\) GB/s, \(\text{fps}_2=59{,}3542\)
   (< 60) — parede de banda.
2. **Passe único (mecanismo):** \(T_1=41{,}472{,}000\) B/quadro,
   \(60T_1=2{,}48832\) GB/s \(<6{,}4\) GB/s, \(\text{fps}_1=154{,}3210\)
   (≥ 60), ganho \(2{,}6\times\).
3. **Tiles:** 2040 tiles de \(64\times64\) cobrem 8 355 840 pixels, acima
   dos 8 294 400 pixels de 4K.
4. **Fronteiras de banda:** em \(B=60T_1=2{,}48832\) GB/s o passe único
   atinge exatamente 60 fps; em \(B=60T_2=6{,}469632\) GB/s os dois passes
   atingem 60 fps; abaixo de \(60T_1\) nenhum caminho atinge 60.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(O=4S\), \(T_2=13S\), \(T_1=5S\), ganho \(13/5\), regiões de banda \(300S\le B<780S\), cena e tiles |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios de resolução e banda, classificação das regiões de 60 fps, fronteiras e tentativas de ganho > 2,6 |
| L5 | `verify_axia.py` | `axia/testes/b0087_hidpi_blit_4k.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: laços de 1080/2160 linhas, baseline 59,354 fps vs passe único 154,321 fps, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia real `axia/testes/b0087_hidpi_blit_4k.ax` soma em laço as
1080 linhas de \(1920\times4\) B (`src == 8294400`) e as 2160 linhas de
\(3840\times4\) B (`out == 33177600`), confirma \(O=4S\), calcula
\(T_2\), \(T_1\), as demandas de banda a 60 fps, as taxas em 6,4 GB/s, o
ganho e a cobertura de 2040 tiles \(64\times64\) em laços aninhados.
Afirma que dois passes excedem 6,4 GB/s (\(59{,}3<\text{fps}_2<59{,}4\)),
que um passe cabe (\(154{,}3<\text{fps}_1<154{,}4\)) e que o ganho é
2,6×, fixando os bits f64 na linha `BITS`. O `src/mecanismo.ax` refaz os
laços de linhas e tiles, calcula tráfego, fps, ganho e `tiles == 2040`,
afirma `fps2 < 60.0`, `fps1 >= 60.0` e \(2{,}599<G<2{,}601\), e imprime os
bits do ganho, de fps2, fps1 e o inteiro 2040 na linha `MECANISMO`.

### Classificação honesta

`VERIFIED_BROKEN`: para a composição HiDPI de 1080p para 4K, o caminho
ingênuo de dois passes excede a banda de 6,4 GB/s a 60 fps (59,354 fps),
mas a escala em passe único direto reduz o tráfego em \(2{,}6\times\)
(107,83 → 41,47 MB/quadro) e atinge 154,321 fps. A parede não é abolida:
o passe único ainda exige 41,47 MB/quadro e 2,48832 GB/s a 60 fps, e a
região de banda \(B<60T_1\) continua impossível para ambos os caminhos.
