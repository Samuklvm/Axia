# B-0117 — Bloat de Memória de Bibliotecas Dinâmicas Não-Paginadas e Relocações PIC/PLT

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Bloat de Memória de Bibliotecas Dinâmicas Não-Paginadas e Relocações PIC/PLT

### Natureza da afirmação

Cada símbolo importado por uma biblioteca compartilhada PIC consome uma
entrada PLT (stub de 16 B), um slot GOT (8 B) e uma relocação `.rela.plt`
(24 B), totalizando \(c=48\) B por símbolo, mais cabeçalhos fixos
(PLT0 16 B + 3 slots GOT reservados 24 B = \(h=40\) B). Para \(S\) símbolos
importados:

\[
B(S) = 48S + 40,\qquad
P(B) = \left\lceil \frac{B}{4096} \right\rceil,\qquad
R(B) = 4096\,P(B).
\]

Com \(S=2048\), \(B=98\,344\) B = \(24\cdot4096+40\), que transborda para 25
páginas (102.400 B) — bloat não-paginado de uma única biblioteca. O mecanismo
Axia usa binding direto/visibilidade oculta (`-Bsymbolic`/hidden) para
internalizar 1536 símbolos: restam 512 imports externos, \(B'=24\,616\) B =
\(6\cdot4096+40\) → 7 páginas (28.672 B). Economia de 73.728 B; páginas
residentes caem de 25 para 7 (\(25/7\approx3{,}5714\times\)); símbolos caem 4×.
A barreira persiste para imports externos genuínos (48 B cada).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | símbolos importados no baseline (2048) | \(\mathbb{Z}_{>0}\) | símbolo |
| \(S'\) | imports externos após internalização (512) | \(\mathbb{Z}_{\ge0}\) | símbolo |
| \(c\) | custo por símbolo: 16+8+24 (48) | \(\mathbb{Z}_{>0}\) | B/símbolo |
| \(h\) | cabeçalho PLT0+GOT reservado (40) | \(\mathbb{Z}_{>0}\) | B |
| \(p\) | tamanho de página (4096) | \(\mathbb{Z}_{>0}\) | B |
| \(B(S)\) | bytes PLT+GOT+RELA (\(48S+40\)) | \(\mathbb{Z}_{>0}\) | B |
| \(P(B)\) | páginas não-paginadas \(\lceil B/p\rceil\) | \(\mathbb{Z}_{>0}\) | página |
| \(R(B)\) | bytes residentes não-paginados \(pP\) | \(\mathbb{Z}_{>0}\) | B |

### Hipóteses

- **H1:** cada símbolo externo gera exatamente um stub PLT (16 B), um slot
  GOT (8 B) e uma relocação `.rela.plt` (24 B).
- **H2:** cabeçalhos fixos somam 40 B; bibliotecas não-paginadas mantêm todas
  as páginas residentes (wired/locked).
- **H3:** símbolos internos com binding direto/hidden não precisam de PLT, GOT
  nem `.rela.plt` (chamada direta PC-relativa).
- **H4:** a página tem 4096 B; qualquer byte ocupado torna a página inteira
  residente.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, unidades, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: 48/40 B, 98344→25 páginas, 24616→7 páginas, economia 73728 B |
| L3 | `verify_numeric.py` | mpmath 100 dps + intervalo + dupla via e bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 configs de S, imports, página e fronteiras de transbordo |
| L5 | `verify_axia.py` | `axia/testes/b0117_plt_reloc.ax` + `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 98344→24616 B, 25→7 páginas (3,5714×) |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0117_plt_reloc.ax` percorre de fato os 2048 símbolos em um laço:
conta 512 externos e 1536 internalizados, acumula os bytes de PLT+GOT+RELA
(48 por símbolo + 40 de cabeçalho) em ambos os regimes e calcula páginas por
`(bytes+4095)/4096`. Confirma 98.344 B → 25 páginas (102.400 B) e 24.616 B → 7
páginas (28.672 B), economia de 73.728 B e razões 3,9951× (bytes) e 3,5714×
(páginas), além das sobras de 40 B nas duas contagens. `src/mecanismo.ax`
repete a contagem dos 512 imports externos, calcula as 7 páginas com laço
`enquanto` e afirma a economia de 73.728 B. Ambos compilam e rodam no
compilador nativo Axia.

### Classificação honesta

`VERIFIED_BROKEN`: o bloat não-paginado cai de 102.400 B para 28.672 B
(3,5714×) e os bytes de relocação caem 3,9951× ao internalizar 1536 símbolos
com binding direto; imports externos remanescentes continuam pagando 48 B cada
e cada página de 4096 B permanece inteira quando tocada.
