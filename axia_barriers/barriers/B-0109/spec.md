# B-0109 — Latência de Fila de Quadros Pré-Renderizados em Drivers Gráficos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Latência de Fila de Quadros Pré-Renderizados em Drivers Gráficos

### Natureza da afirmação

Uma fila de apresentação com profundidade \(d\) quadros já renderizados antes
do quadro exibido segura a imagem por \(d+1\) períodos verticais: o quadro
renderizado agora só aparece depois do quadro atual mais \(d\) quadros
enfileirados. Com período vertical \(V=1000/f\) ms, a latência entrada→fóton é

\[
L(d) = (d+1)V, \qquad
\text{fps}_{\text{teto}}(d) = \frac{1000}{L(d)} = \frac{f}{d+1}.
\]

A fila exige \(d+2\) buffers (frente + \(d\) na fila + o de renderização) e
consome \((d+2)\,W H\, b\) bytes, onde \(b\) é bytes por pixel. Ela absorve
picos de até \(d\,V\) ms sem engasgar. O comportamento baseline \(d=3\) em
60 Hz é \(L=4V=66{,}667\) ms — o driver só entrega 15 fps de latência, e
guarda 5 buffers por quadro. O mecanismo é encurtar a fila para \(d=1\)
(flip queue de 2 quadros): \(L=2V=33{,}333\) ms, teto de 30 fps, 3 buffers;
\(d=0\) atinge \(L=V\) e 60 fps. O preço honesto é reduzir a absorção de
picos de \(3V=50\) ms para \(V=16{,}667\) ms.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(f\) | taxa de atualização (cenário: 60) | \(\mathbb{R}_{>0}\) | Hz |
| \(V\) | período vertical \(=1000/f\) (\(50/3\)) | \(\mathbb{R}_{>0}\) | ms |
| \(d\) | quadros pré-renderizados na fila (cenário: 3→1) | \(\mathbb{N}_{\ge0}\) | quadros |
| \(L(d)\) | latência de apresentação \(=(d+1)V\) | \(\mathbb{R}_{>0}\) | ms |
| \(B(d)\) | buffers dedicados \(=d+2\) | \(\mathbb{N}_{\ge2}\) | buffers |
| \(W,H,b\) | quadro \(1920\times1080\), 4 B/px | \(\mathbb{N}\) | px, B/px |
| \(M(d)\) | memória \(=B(d)\cdot W H b\) | \(\mathbb{R}_{>0}\) | B (MiB) |
| \(P(d)\) | absorção de pico \(=d\,V\) | \(\mathbb{R}_{>0}\) | ms |

### Cenas exatas

1. **Baseline \(d=3\) (60 Hz):** \(L=4\cdot50/3=200/3=66{,}666\ldots\) ms;
   teto de fps \(=1000/(200/3)=15\); buffers \(=5\); memória
   \(=5\cdot8\,294\,400=41\,472\,000\) B \(=40\,500\) KiB
   \(=10\,125/256=39{,}55078125\) MiB; absorção de pico \(=3V=50\) ms.
2. **Mecanismo \(d=1\):** \(L=100/3=33{,}333\ldots\) ms; teto de fps \(=30\)
   (ganho \(2\times\)); buffers \(=3\); memória \(=24\,883\,200\) B
   \(=6075/256=23{,}73046875\) MiB; economia de \(16\,588\,800\) B
   \(=2025/128=15{,}8203125\) MiB; absorção de pico \(=50/3=16{,}666\ldots\)
   ms.
3. **Mecanismo \(d=0\):** \(L=V=16{,}666\ldots\) ms; teto \(=60\) fps (ganho
   \(4\times\)); buffers \(=2\) (\(16\,588\,800\) B).
4. **Varredura \(d=0\ldots8\):** \(L\) cresce estritamente por \(V\); apenas
   \(d=0,1\) ficam em até \(2V\); \(d=2\ldots8\) (7 valores) excedem.

### Hipóteses

- **H1 (período fixo):** \(V=16{,}666\ldots\) ms, sem variação de refresh nem
  vsync adaptativo.
- **H2 (fila cheia):** todos os \(d\) quadros da fila estão ocupados; a latência
  é o pior caso \((d+1)V\), não a média.
- **H3 (swapchain completa):** cada quadro na fila e o da frente ocupam um
  buffer do tamanho \(W H b\); \(d+2\) buffers no total.
- **H4 (pico absorvível):** um engasgo de até \(d\,V\) ms é escondido pela
  fila; acima disso a apresentação falha.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(L=(d+1)V\), \(L(d+1)-L(d)=V\), \(B=d+2\), latências \(200/3,100/3,50/3\), fps 15/30/60, ganhos 2x/4x, bytes/MiB exatos, pico 50 ms; Z3: monotonia, corte \(2V\) e contabilidade inteira |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 configurações aleatórias: linearidade da latência, buffers, memória, MiB, teto de fps, fronteiras e varredura |
| L5 | `verify_axia.py` | `axia/testes/b0109_flip_queue.ax` e `src/mecanismo.ax` reais; controle negativo |
| L6 | `benchmark_axia.py` | Tipo A: 66,67 ms/15 fps/39,55 MiB → 33,33 ms/30 fps/23,73 MiB em 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, barreiras anteriores |

## Mecanismo

`axia/testes/b0109_flip_queue.ax` define `latencia_ms(d, v)=(d+1)*v` e
`buffers(d)=d+2`, avalia o cenário 60 Hz com \(d=3\) e \(d=1\): latências
\(66{,}667\) e \(33{,}333\) ms, tetos de 15 e 30 fps, ganhos \(2\times\)
(\(d=1\)) e \(4\times\) (\(d=0\)), memória de 5 e 3 buffers em bytes e MiB
exatos (\(39{,}55078125\) e \(23{,}73046875\), economia de \(15{,}8203125\)
MiB), e absorção de pico de 50 ms contra \(16{,}667\) ms. Varre \(d=0\ldots8\)
verificando monotonicidade estrita, `buffers=d+2` e que somente \(d=0,1\)
cabem em até \(2V\) (7 excedem), fixando os bits f64 de 14 grandezas.
`src/mecanismo.ax` repete a varredura, determina `d_max=1` para latência
\(\le2V\) e trava os contadores de bytes e MiB.

### Classificação honesta

`VERIFIED_BROKEN`: a latência de fila é quebrada de frente cortando a
profundidade de 3 para 1 — 66,67 ms viram 33,33 ms (\(2\times\)), o teto de
apresentação sobe de 15 para 30 fps e 15,82 MiB de buffers são liberados. O
custo honesto é a absorção de picos cair de 50 ms para 16,67 ms; a latência
mínima de um período vertical e o número de buffers são respeitados como
teto físico.
