# B-0098 — Contenção de Lock Global de Heap em Threads de Streaming de Ativos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Contenção de Lock Global de Heap em Threads de Streaming de Ativos

### Natureza da afirmação

Com \(T\) threads de streaming de ativos, cada uma fazendo \(A\) alocações por
quadro, um alocador com heap global serializa todas as alocações numa seção
crítica de custo \(t_\ell\). O trabalho útil paralelo total \(W\) divide-se por
\(T\). O tempo de quadro baseline é

\[
F_{\mathrm{base}}(T) = \frac{W}{T} + T A t_\ell,
\qquad
F_{1} = W + A t_\ell.
\]

Como o termo de lock cresce com \(T\), o baseline pode ter escalonamento
negativo (\(F_{\mathrm{base}} > F_1\)). O mecanismo Axia dá a cada thread uma
arena (bump allocator) sem lock, com custo \(t_a \ll t_\ell\):

\[
F_{\mathrm{mec}}(T) = \frac{W}{T} + A t_a,
\qquad
G = \frac{F_{\mathrm{base}}}{F_{\mathrm{mec}}}.
\]

O ganho é positivo sempre que \(T t_\ell > t_a\); o teto de escalonamento do
mecanismo é \(T\) (Lei de Amdahl sem seção serial), e a alocação em arena ainda
custa \(A t_a\) por quadro.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(T\) | threads de streaming (cenário: 8) | \(\mathbb{N}_{>0}\) | threads |
| \(A\) | alocações por thread por quadro (50.000) | \(\mathbb{N}_{>0}\) | alocações |
| \(t_\ell\) | seção crítica do lock global (100) | \(\mathbb{R}_{>0}\) | ns |
| \(W\) | trabalho útil paralelo total (8) | \(\mathbb{R}_{>0}\) | ms |
| \(t_a\) | custo de alocação na arena (2) | \(\mathbb{R}_{>0}\) | ns |
| \(F\) | tempo de quadro | \(\mathbb{R}_{>0}\) | ms |
| \(f=1/F\) | taxa de quadros | \(\mathbb{R}_{>0}\) | quadros/s |

### Cenas exatas

1. Alocações por quadro: \(TA = 400.000\); tempo serializado no lock:
   \(TA t_\ell = 40\) ms; trabalho útil por thread \(W/T = 1\) ms;
   \(F_{\text{base}} = 41\) ms \(\Rightarrow 24{,}390\) fps.
2. Monothread: \(F_1 = 8 + 5 = 13\) ms \(\Rightarrow 76{,}923\) fps; com 8 threads o
   baseline escala \(13/41 = 0{,}317\times\) (pior que 1 thread).
3. Arena por thread: \(A t_a = 0{,}1\) ms; \(F_{\text{mec}} = 1{,}1\) ms
   \(\Rightarrow 909{,}091\) fps; \(G = 41/1{,}1 = 37{,}273\times\);
   \(11{,}818\times\) sobre monothread.
4. Fronteira: se \(t_a \ge T t_\ell\), a arena perde (\(G\le1\)); com \(t_a=2\) ns
   e \(T=8\), \(Tt_\ell = 800\) ns, margem de 400×.

### Hipóteses

- **H1:** toda alocação baseline passa por um único mutex global de custo
  \(t_\ell\), sem sobreposição entre threads.
- **H2:** o trabalho útil paralelo \(W\) escala idealmente como \(W/T\).
- **H3:** a arena por thread é privada (sem atomics no caminho rápido) e cada
  alocação custa \(t_a\).
- **H4:** o custo de liberar/reciclar arenas por quadro é desprezível frente a
  \(A t_a\) (reset em bloco O(1)).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e fronteira \(t_a < Tt_\ell\) |
| L2 | `verify_symbolic.py` | SymPy/Z3: diferenças, derivadas, cenário exato e escalonamento negativo |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: T, A, custos, monotonicidade e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0098_heap_lock.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 41 ms → 1,1 ms (37,27×), 400.000 alocações; 3 runs |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0098_heap_lock.ax` calcula em Axia o quadro baseline de 8 threads
com 50.000 alocações cada: 400.000 seções críticas de 100 ns = 40 ms
serializados, mais 1 ms de trabalho útil = 41 ms (24,39 fps), e mostra que isso
é 3,15× pior que monothread (13 ms, 76,92 fps). Com arena por thread, as
alocações caem a 0,1 ms e o quadro fecha em 1,1 ms (909,09 fps), ganho de
37,27× e 11,82× sobre monothread. `src/mecanismo.ax` conta em laço as 8000
seções críticas de um quadro reduzido (8 threads × 1000 alocações) e compara
com 2000 ns de arena na parede (1000 alocações × 2 ns por thread), fixando o
ganho de 400× no alocador.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: troca o heap global com lock por arenas privadas por
thread (bump allocation), eliminando a serialização de 40 ms/quadro e
invertendo o escalonamento negativo (0,317× → 11,82× sobre monothread). O custo
\(A t_a\) por thread e o teto \(T\) de escalonamento permanecem explícitos.
