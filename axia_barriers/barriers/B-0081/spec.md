# B-0081 — Desperdício de Alinhamento de Página de 4 KiB em mmap de Arquivos Fracionados

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Desperdício de Alinhamento de Página de 4 KiB em mmap de Arquivos Fracionados

### Natureza da afirmação

Cada mapeamento `mmap` separado de um fragmento de \(f\) bytes ocupa
\(\lceil f/P\rceil\) páginas de \(P\) bytes, onde \(P=4096\) B. Para \(N\)
fragmentos de mesmo tamanho \(f\),

\[
k = \left\lceil \frac{f}{P} \right\rceil, \qquad
M = N\,k\,P, \qquad
U = N\,f, \qquad
W = M - U, \qquad
w = \frac{W}{M} = 1 - \frac{f}{kP}.
\]

Quando os fragmentos são primeiro empacotados numa arena contígua de
\(U\) bytes e só então mapeados uma vez, o mapeamento passa a ser

\[
M_A = \left\lceil \frac{U}{P} \right\rceil P, \qquad
W_A = M_A - U, \qquad
w_A = \frac{W_A}{M_A}.
\]

As reduções são \(R_M = M/M_A\) (mapeamento) e \(R_W = W/W_A\)
(desperdício). No regime \(f\le P\) tem-se \(k=1\), \(w=1-f/P\), e a arena
nunca mapeia mais páginas do que o mapeamento separado
(\(\lceil Nf/P\rceil\le N\)); a desigualdade é estrita quando \(f\) não é
múltiplo de \(P\) e \(N>1\).

No cenário exato, \(N=64\) fragmentos de \(f=1500\) B em páginas de
\(P=4096\) B: \(U=96\,000\) B, \(k=1\), \(M=64\times4096=262\,144\) B,
\(W=166\,144\) B, \(w = 166\,144/262\,144 = 649/1024 = 0{,}6337890625\).
A arena contígua ocupa \(\lceil 96\,000/4096\rceil = 24\) páginas,
\(M_A = 24\times4096 = 98\,304\) B, \(W_A = 2\,304\) B,
\(w_A = 2304/98304 = 3/128 = 0{,}0234375\), com
\(R_M = 8/3 \approx 2{,}6667\times\) e
\(R_W = 649/9 \approx 72{,}1111\times\). Um arquivo único de 10 000 B
ocupa 3 páginas (12 288 B) e desperdiça 2 288 B; um múltiplo exato de
4096 B tem desperdício zero.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(P\) | tamanho da página (4096) | \(\mathbb{N}_{>0}\) | B |
| \(N\) | número de fragmentos (64) | \(\mathbb{N}_{\ge1}\) | — |
| \(f\) | tamanho de cada fragmento (1500) | \(\mathbb{N}_{>0}\) | B |
| \(k=\lceil f/P\rceil\) | páginas por fragmento (1) | \(\mathbb{N}_{\ge1}\) | — |
| \(U=Nf\) | bytes úteis (96.000) | \(\mathbb{N}_{>0}\) | B |
| \(M=NkP\) | bytes mapeados separadamente (262.144) | \(\mathbb{N}_{>0}\) | B |
| \(W=M-U\) | bytes desperdiçados (166.144) | \(\mathbb{N}_{\ge0}\) | B |
| \(w=W/M\) | fração desperdiçada (649/1024) | \([0,1)\) | — |
| \(M_A=\lceil U/P\rceil P\) | bytes mapeados pela arena (98.304) | \(\mathbb{N}_{>0}\) | B |
| \(W_A=M_A-U\) | desperdício da arena (2.304) | \(\mathbb{N}_{\ge0}\) | B |
| \(w_A=W_A/M_A\) | fração desperdiçada pela arena (3/128) | \([0,1)\) | — |
| \(R_M=M/M_A\) | redução de mapeamento (8/3) | \(\mathbb{R}_{>0}\) | — |
| \(R_W=W/W_A\) | redução de desperdício (649/9) | \(\mathbb{R}_{>1}\) | — |

### Hipóteses

- **H1:** cada fragmento é mapeado separadamente e o kernel arredonda o
  mapeamento para páginas inteiras de \(P=4096\) B; não há compartilhamento
  de página entre mapeamentos distintos.
- **H2:** os 64 fragmentos têm exatamente 1500 B cada e são todos
  não-vazios; o total útil é \(64\times1500=96\,000\) B.
- **H3:** a arena contígua empacota os fragmentos sem padding entre eles e
  é mapeada uma única vez, arredondando apenas a cauda final para páginas
  inteiras.
- **H4:** o desperdício é medido em bytes mapeados menos bytes úteis,
  deterministicamente, sem contar metadados de VMA nem overhead do kernel.

### Cenas exatas

1. **mmap separado:** \(M=262\,144\) B, \(W=166\,144\) B,
   \(w=0{,}6337890625\) (63,38% do mapeamento é desperdício).
2. **Arena contígua:** \(M_A=98\,304\) B, \(W_A=2\,304\) B,
   \(w_A=0{,}0234375\) (2,34%), redução de mapeamento
   \(8/3\times\) e de desperdício \(649/9\times\).
3. **Fronteiras:** arquivo de 10 000 B → 3 páginas, 2 288 B de cauda;
   arquivos de 4096 B e 8192 B → desperdício zero; 4097 B → 2 páginas.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(w=1-f/(kP)\), caso \(f\le P\), frações exatas 649/1024, 3/128, 8/3, 649/9 e desigualdades \(M_A\le M\), \(w_A\le w\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios \((P,f,N)\), fronteiras e tentativas de superestimar o desperdício |
| L5 | `verify_axia.py` | `axia/testes/b0081_mmap_page_waste.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: baseline 262.144 B mapeados vs arena 98.304 B, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia real `axia/testes/b0081_mmap_page_waste.ax` implementa
`paginas_para(bytes, pagina) = (bytes + pagina - 1) / pagina` e executa um
laço sobre os 64 fragmentos, somando úteis, páginas e bytes mapeados.
Afirma `paginas_total == 64`, `mapeados == 262144` e
`desperdicio == 166144`, além das fronteiras 10 000 B (3 páginas, 2288 B),
4096 B (1 página), 4097 B (2 páginas) e 8192 B (zero desperdício). Em
seguida empacota os fragmentos num offset contínuo (`offset == 96000`),
calcula `mapeado_arena = paginas_para(offset, pagina) * pagina` (98 304 B),
o desperdício da arena (2 304 B), as frações \(w\) e \(w_A\), e as reduções
de desperdício (72,11×) e de mapeamento (2,67×), fixando os bits f64 na
linha `BITS`. O `src/mecanismo.ax` refaz os dois mapeamentos em laços
independentes, confirma `mapeado_sep == 262144`, `mapeado_arena == 98304`,
\(72{,}11<R_W<72{,}12\) e \(w_A<0{,}03\), e imprime os bits de \(w\),
\(w_A\), \(R_W\) e \(R_M\). Ambos compilam e executam no runtime nativo.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a hipótese de mapear cada fragmento
individualmente em páginas de 4 KiB é substituída pelo empacotamento numa
arena contígua única antes do `mmap`, reduzindo o mapeamento em \(8/3\times\)
e o desperdício em \(649/9\times\) (de 63,38% para 2,34%). O alinhamento de
página continua obrigatório na arena; o que muda é o modelo de empacotamento,
e a cauda final de até \(P-1\) bytes permanece como custo físico.
