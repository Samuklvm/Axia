# B-0099 — Expansão para RGBA8 na Ausência de Suporte de Hardware a ASTC/ETC2/BCn

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Expansão para RGBA8 na Ausência de Suporte de Hardware a ASTC/ETC2/BCn

### Natureza da afirmação

Quando a GPU não tem amostragem nativa de texturas comprimidas, o driver
expande cada bloco comprimido para RGBA8 não comprimido (32 bpp). Para uma
textura \(W\times H\):

\[
B_{\mathrm{RGBA8}} = \frac{32}{8}WH = 4WH,\qquad
B_{\mathrm{ASTC}} = \left\lceil\frac{W}{8}\right\rceil
\left\lceil\frac{H}{8}\right\rceil \cdot 16,
\]

com taxas de bits ASTC 8×8 = \(128/64 = 2\) bpp (16× menor), ETC2 RGB8 4×4 =
\(64/16 = 4\) bpp (8× menor) e BC7 4×4 = \(128/16 = 8\) bpp (4× menor). Com
\(T\) texturas, a expansão multiplica memória e upload por 16 (ASTC):

\[
M_{\mathrm{exp}} = T\,B_{\mathrm{RGBA8}},\quad
M_{\mathrm{comp}} = T\,B_{\mathrm{ASTC}},\quad
t_{\mathrm{up}} = \frac{M}{BW}.
\]

O mecanismo Axia mantém os blocos ASTC comprimidos em RAM e decodifica por
bloco 8×8 apenas os blocos tocados na tela, em cache de tile:

\[
N_{\mathrm{blocos}} = \left\lceil\frac{P_{\mathrm{tela}}}{64}\right\rceil,\quad
C_{\mathrm{dec}} = 200\,N_{\mathrm{blocos}},\quad
\Delta_{\mathrm{dec}} = \frac{C_{\mathrm{dec}}}{f}.
\]

O custo honesto é a decodificação por frame (2,16 ms para 1080p, 12,96% do
orçamento de 16,667 ms a 60 Hz); em troca, memória e upload caem 16× e a leitura
de textura cai de 32 bpp para 2 bpp.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(W,H\) | dimensões da textura (cenário: 4096×4096) | \(\mathbb{N}_{>0}\) | texels |
| \(T\) | número de texturas (16) | \(\mathbb{N}_{>0}\) | texturas |
| \(BW\) | banda de upload (8) | \(\mathbb{R}_{>0}\) | GB/s |
| \(P_{\mathrm{tela}}\) | pixels da tela (1920×1080) | \(\mathbb{N}_{>0}\) | px |
| \(c_b\) | custo de decodificação por bloco (200) | \(\mathbb{R}_{>0}\) | ciclos |
| \(f\) | frequência da GPU/CPU (3) | \(\mathbb{R}_{>0}\) | GHz |
| \(M\) | pegada de memória | \(\mathbb{R}_{>0}\) | B |
| \(\Delta_{\mathrm{dec}}\) | tempo de decodificação por frame | \(\mathbb{R}_{>0}\) | ms |

### Cenas exatas

1. 4096×4096: RGBA8 = 67.108.864 B (64 MiB); ASTC 8×8 = 4.194.304 B (4 MiB),
   razão exata 16×; ETC2 = 8 MiB (8×); BC7 = 16 MiB (4×).
2. 16 texturas: RGBA8 expandido = 1.073.741.824 B (1 GiB); ASTC = 67.108.864 B
   (64 MiB). Upload a 8 GB/s: 134,217728 ms expandido vs 8,388608 ms comprimido.
3. Decodificação sob demanda em 1080p: 2.073.600/64 = 32.400 blocos;
   \(6,48\times10^6\) ciclos = 2,16 ms/frame = 12,96% do orçamento de 60 Hz.
4. Banda de leitura: 1080p a 60 Hz lê 497,664 MB/s em RGBA8 contra 31,104 MB/s
   em ASTC 2 bpp; economia de 466,56 MB/s.
5. Fronteira: para dimensões não múltiplas de 8, o padding de blocos faz a razão
   cair abaixo de 16×; o limite superior 16× só é atingido com alinhamento.

### Hipóteses

- **H1:** sem suporte nativo, o driver precisa materializar RGBA8 (4 B/texel)
  para amostragem.
- **H2:** ASTC 8×8 usa bloco de 16 B para 64 texels; ETC2 4×4 usa 8 B para 16;
  BC7 4×4 usa 16 B para 16.
- **H3:** o upload ocorre a banda constante \(BW\) e não há compressão no
  barramento.
- **H4:** o decodificador por software toca um bloco 8×8 por 64 pixels de tela
  e custa \(c_b\) ciclos por bloco.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e fronteira de padding |
| L2 | `verify_symbolic.py` | SymPy/Z3: bpp, razões 16/8/4, memórias, upload e decodificação |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: dimensões alinhadas/desalinhadas, orçamento, bordas |
| L5 | `verify_axia.py` | `axia/testes/b0099_rgba8_expand.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 1 GiB → 64 MiB, upload 134,2 → 8,39 ms; 3 runs |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0099_rgba8_expand.ax` calcula em Axia os tamanhos RGBA8, ASTC,
ETC2 e BC7 de uma textura 4096×4096, as razões exatas 16×/8×/4×, a memória de 16
texturas (1 GiB expandido vs 64 MiB comprimido), os tempos de upload (134,22 ms
vs 8,39 ms a 8 GB/s), os 32.400 blocos de 1080p, os 6,48M ciclos e os 2,16 ms de
decodificação por frame (12,96% do orçamento de 60 Hz) e a economia de banda de
leitura (466,56 MB/s). `src/mecanismo.ax` executa a decodificação por streaming
de 64 blocos ASTC: lê 1024 B comprimidos e expande um bloco 8×8 por vez em tile
local de 256 B, gerando 4096 texels com checksum determinístico e pico de 1280 B
contra 16.384 B do buffer expandido completo (12,8× de economia).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: mantém a textura no formato de bloco comprimido
(ASTC 2 bpp) em RAM e decodifica sob demanda em cache de tile, reduzindo memória
e upload em 16× e banda de leitura em 16×. O custo de decodificação de 2,16 ms
por frame (12,96% do orçamento de 60 Hz) é explicitamente cobrado.
