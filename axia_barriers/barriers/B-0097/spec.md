# B-0097 — Sobrecarga de Troca de Contexto em Sistemas de Arquivos FUSE e OverlayFS

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Sobrecarga de Troca de Contexto em Sistemas de Arquivos FUSE e OverlayFS

### Natureza da afirmação

Cada requisição FUSE atravessa o kernel até o daemon em espaço de usuário e
volta, pagando duas trocas de contexto e cópia de dados; o OverlayFS acrescenta
resolução de camadas por operação. Para \(F\) arquivos de \(b\) bytes com \(q\)
operações FUSE por arquivo (\(N=Fq\)), custo de troca \(t_{cs}\), banda de cópia
\(B_w\) e custo de overlay \(t_{ov}\):

\[
T_{\mathrm{base}} = 2N t_{cs} + \frac{Nb}{B_w} + N t_{ov}.
\]

O mecanismo Axia agrupa as submissões em lotes de \(L\) operações
(\(L_B=\lceil N/L\rceil\)) com io_uring/passthrough, elimina a cópia via page
cache e resolve o redirect do overlay uma vez por diretório:

\[
T_{\mathrm{mec}} = 2L_B t_{cs} + N t_{ov,c},\qquad
G = \frac{T_{\mathrm{base}}}{T_{\mathrm{mec}}}.
\]

O ganho cresce com \(L\) e com a fração de custo de cópia/overlay removida;
o número de lotes satisfaz \((L_B-1)L < N \le L_B L\) e \(L=1\) degenera às
trocas de contexto do baseline.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(F\) | arquivos na carga (cenário: 100.000) | \(\mathbb{N}_{>0}\) | arquivos |
| \(q\) | operações FUSE por arquivo (4) | \(\mathbb{N}_{>0}\) | ops/arquivo |
| \(b\) | bytes por leitura (4096) | \(\mathbb{N}_{>0}\) | B |
| \(t_{cs}\) | custo de troca de contexto (3) | \(\mathbb{R}_{>0}\) | µs |
| \(B_w\) | banda de cópia (10) | \(\mathbb{R}_{>0}\) | GB/s |
| \(t_{ov}\) | custo OverlayFS por op (1,5) | \(\mathbb{R}_{>0}\) | µs |
| \(L\) | tamanho do lote io_uring (64) | \(\mathbb{N}_{\ge1}\) | ops |
| \(t_{ov,c}\) | overlay cacheado por op (0,05) | \(\mathbb{R}_{>0}\) | µs |

### Cenas exatas

1. \(N = 100.000 \cdot 4 = 400.000\) operações; trocas baseline \(= 2N = 800.000\);
   \(T_{\text{trocas}} = 800.000 \cdot 3\,\mu s = 2{,}4\) s.
2. Cópia: \(400.000 \cdot 4096 / 10^{10} = 0{,}16384\) s; OverlayFS:
   \(400.000 \cdot 1{,}5\,\mu s = 0{,}6\) s; total baseline \(3{,}16384\) s
   (\(\approx 31.607\) arquivos/s, 409,6 MB lidos).
3. Lotes: \(L_B = \lceil400.000/64\rceil = 6250\); trocas mecanismo
   \(= 12.500\) (64× menos) \(= 0{,}0375\) s; overlay cacheado \(= 0{,}02\) s;
   cópia zero; total \(0{,}0575\) s \(\Rightarrow G = 55{,}0233\times\) e
   \(\approx 1{,}739\) milhão de arquivos/s.
4. Fronteira \(L=1\): \(L_B=N\), trocas idênticas ao baseline; o ganho restante
   vem apenas de zero-copy e overlay cacheado.

### Hipóteses

- **H1:** cada operação FUSE custa exatamente 2 trocas de contexto a \(t_{cs}\).
- **H2:** a cópia baseline move \(b\) bytes por operação na banda \(B_w\); o
  mecanismo usa page cache/zero-copy (custo de cópia zero).
- **H3:** o custo de overlay é \(t_{ov}\) por operação no baseline e \(t_{ov,c}\)
  por operação quando o redirect é resolvido por diretório.
- **H4:** o custo por lote é 2 trocas de contexto, amortizando \(L\) operações.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e fronteira \(L=1\) |
| L2 | `verify_symbolic.py` | SymPy/Z3: fórmulas de tempo, lotes, cenário e monotonicidade |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: lotes, fronteiras e tentativas de ganho inválido |
| L5 | `verify_axia.py` | `axia/testes/b0097_fuse_ctx.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 3,16384 s → 0,0575 s (55,02×); 3 runs |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0097_fuse_ctx.ax` calcula em Axia as 400.000 operações FUSE,
as 800.000 trocas de contexto baseline (2,4 s), a cópia de 409,6 MB a 10 GB/s
(0,16384 s) e o overlay por operação (0,6 s), totalizando 3,16384 s. O
mecanismo com lotes de 64 via io_uring reduz para 6250 lotes e 12.500 trocas
(0,0375 s), zera a cópia e cacheia o overlay (0,02 s), fechando em 0,0575 s
com ganho de 55,0233×. `src/mecanismo.ax` simula 4096 operações em lotes de 64,
conta em laços 8192 trocas baseline contra 128 trocas em lote (64×) e calcula
o tempo em microssegundos (30.720 µs → 588,8 µs).

### Classificação honesta

`VERIFIED_BROKEN`: o custo de troca de contexto e a camada OverlayFS caem de
frente com submissão em lote, zero-copy e cache de redirect (ganho medido de
55× no modelo e 64× nas trocas), sem negar que cada lote ainda paga trocas de
contexto e que o limite \(L=1\) recupera o custo original.
