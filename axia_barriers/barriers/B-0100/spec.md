# B-0100 — Parede de Atlas de Glifos e Fontes CJK (MSDF / SDF Texture Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Parede de Atlas de Glifos e Fontes CJK (MSDF / SDF Texture Wall)

### Natureza da afirmação

Um conjunto CJK usa \(G\) glifos (cenário: 20.000 ideogramas). Cada glifo ocupa
uma célula \(C\times C\) numa página de atlas \(D\times D\). Um atlas MSDF usa
3 canais (RGB8, 3 B/px) e um SDF usa 1 canal (1 B/px):

\[
s = \left(\frac{D}{C}\right)^2,\qquad
B_{\mathrm{glifo}} = C^2 c,\qquad
N_p = \left\lceil\frac{G}{s}\right\rceil,\qquad
B_{\mathrm{atlas}} = N_p D^2 c.
\]

Com \(C=64\), \(D=4096\), \(s = 4096\) glifos/página; 20.000 glifos exigem
\(N_p=5\) páginas. MSDF ocupa \(5\cdot 4096^2\cdot 3 = 251.658.240\) B
(240 MiB) e excede o orçamento móvel de 128 MiB; SDF ocupa 83.886.080 B e cabe.
O mecanismo Axia usa cache SDF sob demanda com 1 página (4096 glifos, 16 MiB)
para o working set visível \(W_s = 3000\) glifos:

\[
B_{\mathrm{cache}} = D^2,\qquad
\rho = \frac{W_s}{s},\qquad
G_t = \frac{G\,t_{\mathrm{MSDF}}}{W_s\,t_{\mathrm{SDF}}}.
\]

O custo honesto é a geração/evicção sob demanda e a taxa de preenchimento
\(\rho=73{,}24\%\) de uma página quando o working set cresce.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(G\) | glifos do conjunto CJK (20.000) | \(\mathbb{N}_{>0}\) | glifos |
| \(C\) | lado da célula (64) | \(\mathbb{N}_{>0}\) | px |
| \(D\) | lado da página do atlas (4096) | \(\mathbb{N}_{>0}\) | px |
| \(c\) | canais (SDF 1; MSDF 3) | \(\{1,3\}\) | canais |
| \(s=(D/C)^2\) | slots por página (4096) | \(\mathbb{N}_{>0}\) | glifos/página |
| \(N_p=\lceil G/s\rceil\) | páginas necessárias (5) | \(\mathbb{N}_{>0}\) | páginas |
| \(W_s\) | glifos visíveis no working set (3000) | \(\mathbb{N}_{>0}\) | glifos |
| \(t_{\mathrm{MSDF}},t_{\mathrm{SDF}}\) | custo de geração (150/100) | \(\mathbb{R}_{>0}\) | µs/glifo |

### Cenas exatas

1. Por glifo 64×64: SDF 4096 B; MSDF 12.288 B (3×). 20.000 glifos brutos:
   81.920.000 B SDF e 245.760.000 B MSDF.
2. Páginas: \(s=4096\); \(N_p=\lceil20000/4096\rceil=5\). Atlas alinhado:
   SDF 83.886.080 B (80 MiB), MSDF 251.658.240 B (240 MiB). Orçamento de 128 MiB:
   MSDF excede; SDF cabe.
3. Cache sob demanda: 1 página SDF = 16.777.216 B (16 MiB), 4096 slots; working
   set de 3000 glifos ocupa \(3000/4096 = 73{,}2421875\%\).
4. Geração: MSDF completo \(20000\cdot150\,\mu s = 3{,}0\) s; cache SDF
   \(3000\cdot100\,\mu s = 0{,}3\) s \(\Rightarrow G_t = 10\times\);
   memória \(251.658.240/16.777.216 = 15\times\) menor.
5. Fronteira: se \(W_s>4096\) ou \(G\le4096\), a vantagem de páginas muda
   (\(N_p=1\) para \(G\le4096\)); o cache precisa de evicção LRU quando o
   working set excede a capacidade.

### Hipóteses

- **H1:** cada glifo ocupa uma célula fixa \(C\times C\) sem empacotamento
  irregular.
- **H2:** páginas são potências de dois com \(D\) múltiplo de \(C\); o atlas é
  alinhado em páginas inteiras.
- **H3:** MSDF tem 3 canais e SDF 1 canal, ambos 8 bits por canal.
- **H4:** a geração é linear no número de glifos gerados, com custos distintos
  \(t_{\mathrm{MSDF}}\) e \(t_{\mathrm{SDF}}\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e fronteira de capacidade |
| L2 | `verify_symbolic.py` | SymPy/Z3: slots, páginas, bytes, orçamento, razões 15×/10× |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: G, célula, página, canais, orçamento, working set |
| L5 | `verify_axia.py` | `axia/testes/b0100_cjk_atlas.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 240 MiB/3,0 s → 16 MiB/0,3 s (15×/10×); 3 runs |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0100_cjk_atlas.ax` calcula em Axia os 4096 slots por página
4096×4096 com células 64×64, os tamanhos brutos SDF/MSDF (80/240 MiB), as 5
páginas necessárias, os atlas alinhados (83.886.080 B vs 251.658.240 B), a
rejeição do MSDF pelo orçamento de 128 MiB, o cache SDF de 16.777.216 B com
working set de 3000 glifos (73,24% de ocupação), os tempos de geração (3,0 s vs
0,3 s = 10×) e a redução de memória de 15×. `src/mecanismo.ax` simula 8000
requisições cíclicas sobre 3000 glifos num cache de 4096 slots: 3000 misses a
frio e 5000 hits, confirma ausência de colisão (`glifo % 4096 == glifo`) e
calcula 12.288.000 B usados na página de 16.777.216 B (73,24%).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: substitui o atlas MSDF completo de 240 MiB (que não
cabe em 128 MiB) por um cache SDF sob demanda de 16 MiB (1 página), com 15×
menos memória e 10× menos tempo de geração para o working set. O custo de
evicção/regeneração quando o working set excede 4096 glifos permanece
explícito.
