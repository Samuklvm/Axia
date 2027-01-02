# B-0105 — Colapso de Fill-Rate por Overdraw de Partículas Volumétricas em Câmera Próxima

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Colapso de Fill-Rate por Overdraw de Partículas Volumétricas em Câmera Próxima

### Natureza da afirmação

Um sistema de partículas volumétricas desenha \(N\) quads *billboard* de
meia-largura \(r\) (em metros) a distância \(d\) de uma câmera com campo de visão
vertical \(\theta\). A projeção perspectiva em viewport \(W\times H\) dá o lado
projetado (em pixels)

\[
\ell(d) = \frac{r\,H}{d\,\tan(\theta/2)} \overset{\theta=60^\circ}{=} \frac{r\,H\sqrt{3}}{d},
\qquad
A(d) = \ell(d)^2 = \frac{3r^2H^2}{d^2}.
\]

Com \(N\) partículas, o número de fragmentos por quadro cresce como o inverso do
quadrado da distância:

\[
F(d) = N\,A(d) = \frac{3N r^2 H^2}{d^2}.
\]

O orçamento de fill-rate para \(f\) quadros por segundo é \(F_{\text{orc}} = R/f\)
fragmentos por quadro, onde \(R\) é a taxa de preenchimento em pixels/s. A
distância crítica em que o baseline cruza o orçamento é

\[
d^* = \sqrt{\frac{3N r^2 H^2 f}{R}}.
\]

O mecanismo é limitar o lado do billboard em espaço de tela a \(L_{\max}\)
pixels, isto é, \(A_{\text{clamp}}(d) = \min(\ell(d),L_{\max})^2\), o que
degrada suavemente partículas próximas em vez de deixar o custo explodir; o
clamp engaja para \(d < d_c = rH\sqrt{3}/L_{\max}\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(W,H\) | resolução do viewport (cenário: \(1920\times1080\)) | \(\mathbb{N}_{\ge1}\) | px |
| \(\theta\) | FOV vertical (cenário: \(60^\circ\), \(\tan 30^\circ=1/\sqrt3\)) | \((0,\pi)\) | rad |
| \(r\) | meia-largura do billboard (cenário: \(1/16\) m \(=0{,}0625\)) | \(\mathbb{R}_{>0}\) | m |
| \(N\) | número de partículas (cenário: 2000) | \(\mathbb{N}_{\ge1}\) | — |
| \(d\) | distância da partícula à câmera (cenário: \(0{,}5\)) | \(\mathbb{R}_{>0}\) | m |
| \(R\) | fill-rate (cenário: \(2\times10^9\)) | \(\mathbb{R}_{>0}\) | px/s |
| \(f\) | taxa-alvo (cenário: 60) | \(\mathbb{R}_{>0}\) | Hz |
| \(L_{\max}\) | teto de lado projetado (cenário: 128) | \(\mathbb{R}_{>0}\) | px |
| \(F(d)\) | fragmentos por quadro | \(\mathbb{R}_{>0}\) | fragmentos |
| \(d^*,d_c\) | distância crítica e de engajamento do clamp | \(\mathbb{R}_{>0}\) | m |

### Cenas exatas

1. **Baseline em \(d=0{,}5\) m:** \(A=54\,675\) px, \(F=109\,350\,000\)
   fragmentos, tempo \(=54{,}675\) ms, \(18{,}29\) fps, overdraw \(=52{,}734375\times\)
   a tela (\(3375/64\)), excedendo o orçamento \(R/60=33\,333\,333{,}33\).
2. **Distâncias:** \(d=1\) m \(F=27\,337\,500\) (cabe);
   \(d=0{,}75\) m \(F=48\,600\,000\) (colapsa); \(d=0{,}25\) m
   \(F=437\,400\,000\) (overdraw \(210{,}9375\times\)); \(d=0{,}1\) m
   \(F=2\,733\,750\,000\).
3. **Fronteiras:** \(d^*=\sqrt{6561/8000}=81\sqrt5/200\approx0{,}905608\) m;
   \(d_c=135\sqrt3/256\approx0{,}913386\) m; \(d^*<d_c\).
4. **Mecanismo:** \(L_{\max}=128\) px \(\Rightarrow F_{\text{clamp}}\le
   2000\cdot16384=32\,768\,000 < F_{\text{orc}}\); tempo \(=16{,}384\) ms;
   \(61{,}03515625\) fps. Ganho em \(d=0{,}5\): \(54\,675/16\,384=3{,}337097\times\);
   em \(d=0{,}25\): \(13{,}348389\times\). O clamp fica ativo em 364 das 400
   distâncias da varredura \(0{,}02\)–\(1{,}0\) m.

### Hipóteses

- **H1 (billboards quadrados):** cada partícula é um quad alinhado à tela; a
  área projetada é o quadrado do lado.
- **H2 (camada única em \(d\)):** todas as \(N\) partículas estão à mesma
  distância \(d\); para várias camadas os fragmentos somam
  \(\sum_i N_i A(d_i)\) e a mais próxima domina.
- **H3 (fill-rate constante):** \(R\) é a taxa sustentável de fragmentos do
  hardware; todos os fragmentos são sombreados (blending aditivo, sem early-z).
- **H4 (clamp de tamanho):** limitar o lado a \(L_{\max}\) preserva a posição e
  muda apenas a área do billboard, custo computacional \(O(1)\) por partícula.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: área \(3r^2H^2/d^2\), derivada negativa, limite \(\infty\), \(d^*\), \(d_c\), ganho \(54675/16384\); Z3: desigualdades inteiras do orçamento |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários racionais exatos: lei \(1/d^2\), orçamento, clamp, fronteiras \(d^*,d_c\), casos extremos |
| L5 | `verify_axia.py` | `axia/testes/b0105_particle_overdraw.ax` e `src/mecanismo.ax` reais; controle negativo |
| L6 | `benchmark_axia.py` | Tipo A: 109,35M fragmentos/18,29 fps → 32,768M/16,384 ms/61,035 fps em 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, barreiras anteriores |

## Mecanismo

No núcleo Axia, `axia/testes/b0105_particle_overdraw.ax` calcula a projeção
perspectiva real com \(\sqrt3\) obtido por Newton (`raiz_f64`), projeta o lado
do billboard em pixels, eleva ao quadrado e multiplica por \(N\) para obter
\(F(d)\). O programa varre cinco distâncias e uma grade fina de 200 distâncias
entre \(0{,}05\) e \(1{,}0\) m, contando colapsos do baseline (4 de 5 na lista;
181 de 200 na grade fina) contra zero violações do clamp de 128 px. Também
verifica as fronteiras \(0{,}90\)/\(0{,}91\) m e fixa os bits f64 dos doze
valores-chave. `src/mecanismo.ax` percorre 400 distâncias entre \(0{,}02\) e
\(1{,}0\) m aplicando o clamp e comprovando que o pior caso é exatamente
\(32\,768\,000\) fragmentos, com 364 distâncias sob atuação do clamp e 361
colapsos do baseline, além do ganho exato \(3{,}33709716796875\times\) em
\(d=0{,}5\) m.

### Classificação honesta

`VERIFIED_BROKEN`: o colapso de fill-rate por overdraw é quebrado de frente
para esta cena pelo teto de tamanho em tela, com ganho medido de \(3{,}337\times\)
em \(0{,}5\) m (e crescente como \(1/d^2\)). O custo honesto é a partícula
próxima perder resolução visual acima de 128 px; o orçamento de fill-rate
continua sendo um teto físico respeitado (permanece dentro de \(R/f\)).
