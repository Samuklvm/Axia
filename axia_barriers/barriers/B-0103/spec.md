# B-0103 — Parede de Banda no Resolve de MSAA Fora de Memória On-Tile

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Parede de Banda no Resolve de MSAA Fora de Memória On-Tile

### Natureza da afirmação

Um alvo \(W\times H\) com MSAA de \(S\) amostras e texel RGBA8 de \(t=4\) B,
resolvido fora da memória on-chip (DRAM), paga por pixel: \(S t\) B de escrita
das amostras, \(S t\) B de leitura no resolve e \(t\) B de escrita do pixel
resolvido:

\[
b_{\mathrm{off}} = 2St + t = (2S+1)t,\qquad
b_{\mathrm{tile}} = t,
\]
\[
F_{\mathrm{off}} = P b_{\mathrm{off}},\quad
F_{\mathrm{tile}} = P t,\quad
BW_{\mathrm{off}} = F_{\mathrm{off}} f_{\mathrm{alvo}},\quad
U_{\mathrm{off}} = \frac{BW_{\mathrm{off}}}{B_{\mathrm{DRAM}}}.
\]

Em arquitetura on-tile (TBDR), as \(S\) amostras permanecem na SRAM de tile
\(W_t\times H_t\) e apenas o texel resolvido (\(t\) B) vai à DRAM; a razão de
banda é exatamente \(2S+1\):

\[
G = \frac{b_{\mathrm{off}}}{b_{\mathrm{tile}}} = 2S+1,\qquad
N_{\mathrm{tiles}} = \frac{\mathrm{SRAM}}{W_t H_t S t},\qquad
f_{\max} = \frac{B_{\mathrm{DRAM}}}{F}.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(P=WH\) | pixels do alvo (1920×1080 = 2.073.600) | \(\mathbb{N}_{>0}\) | px |
| \(S\) | amostras MSAA (8) | \(\mathbb{N}_{>0}\) | amostras/px |
| \(t\) | bytes por amostra RGBA8 (4) | \(\mathbb{N}_{>0}\) | B |
| \(f_{\mathrm{alvo}}\) | taxa alvo (120) | \(\mathbb{R}_{>0}\) | Hz |
| \(B_{\mathrm{DRAM}}\) | orçamento de banda (12) | \(\mathbb{R}_{>0}\) | GB/s |
| \(W_t,H_t\) | dimensões do tile (32×32) | \(\mathbb{N}_{>0}\) | px |
| \(\mathrm{SRAM}\) | SRAM de tile (256 KiB = 262.144 B) | \(\mathbb{N}_{>0}\) | B |
| \(U\) | utilização do orçamento de banda | \(\mathbb{R}_{\ge0}\) | — |

### Cenas exatas

1. Baseline off-chip: \(b_{\mathrm{off}} = 2\cdot8\cdot4 + 4 = 68\) B/px;
   \(F_{\mathrm{off}} = 2.073.600\cdot68 = 141.004.800\) B/frame;
   \(BW_{\mathrm{off}} = 16.920.576.000\) B/s (16,9206 GB/s) a 120 Hz.
2. Orçamento de 12 GB/s: \(U_{\mathrm{off}} = 1{,}410048\) (141,0%);
   teto \(f_{\max,\mathrm{off}} = 12\cdot10^9/141.004.800 \approx 85{,}1035\) fps.
3. On-tile: \(b_{\mathrm{tile}}=4\) B/px;
   \(F_{\mathrm{tile}} = 8.294.400\) B/frame;
   \(BW_{\mathrm{tile}} = 995.328.000\) B/s (0,9953 GB/s);
   \(U_{\mathrm{tile}} = 0{,}082944\) (8,29%); teto \(\approx1.446{,}759\) fps.
4. Razão: \(68/4=17=2S+1\); bytes economizados por frame:
   \(141.004.800-8.294.400 = 132.710.400\) B.
5. Tile: \(32\cdot32\cdot8\cdot4 = 32.768\) B (32 KiB); 256 KiB de SRAM
   comportam exatamente 8 tiles. Fronteira: tile maior que a SRAM não pode
   residir on-chip e volta ao caminho off-chip.

### Hipóteses

- **H1:** o caminho off-chip grava as \(S\) amostras, relê as \(S\) amostras no
  resolve e grava o texel resolvido — tráfego \(2St+t\) por pixel.
- **H2:** o caminho on-tile mantém as amostras na SRAM durante o resolve e
  exporta somente \(t\) B/px resolvidos para a DRAM.
- **H3:** a banda é limitada apenas pela DRAM a \(B_{\mathrm{DRAM}}=12\) GB/s,
  sem compressão de cor nem cache de escrita.
- **H4:** cada tile de \(W_t\times H_t\) px ocupa exatamente \(W_tH_tSt\)
  bytes de SRAM.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e fronteira de SRAM |
| L2 | `verify_symbolic.py` | SymPy/Z3: tráfego por pixel, razão \(2S+1\), banda, utilização e tetos |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: resoluções, MSAA, texel, bandas e SRAM |
| L5 | `verify_axia.py` | `axia/testes/b0103_msaa_resolve.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 16,92 GB/s (141%) → 0,995 GB/s (8,29%), 17×; 3 runs |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0103_msaa_resolve.ax` calcula em Axia os 2.073.600 pixels de
1080p, 68 B/px off-chip contra 4 B/px on-tile (razão 17×), 141.004.800 B/frame
off-chip (16,9206 GB/s a 120 Hz, 141,0% do orçamento, teto 85,10 fps) e
8.294.400 B/frame on-tile (0,9953 GB/s, 8,29% do orçamento, teto 1.446,8 fps),
além do tile de 32 KiB, 8 tiles residentes em 256 KiB e 132,71 MB/frame
economizados. `src/mecanismo.ax` simula uma imagem 256×256 em 64 tiles 32×32:
resolve 8 amostras por pixel em laço, produz checksum determinístico 8.323.072,
escreve 262.144 B resolvidos na DRAM e compara com 4.456.448 B do caminho
off-chip (razão 17×).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: mantém as amostras MSAA na SRAM do tile e resolve
ali dentro, reduzindo o tráfego de DRAM de 68 B/px para 4 B/px (17×) e a
utilização de banda de 141,0% para 8,29% do orçamento a 120 Hz. O requisito de
SRAM (32 KiB por tile, 8 tiles em 256 KiB) e a volta ao caminho off-chip quando
o tile não cabe permanecem explícitos.
