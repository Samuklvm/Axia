# B-0093 — Barreira de Busca em Arquivos Sólidos Comprimidos (Solid Archive Seek Wall — 7z/tar.xz)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Barreira de Busca em Arquivos Sólidos Comprimidos (Solid Archive Seek Wall — 7z/tar.xz)

### Natureza da afirmação

Num arquivo sólido (7z/tar.xz com bloco único), os arquivos compartilham um
único fluxo comprimido contínuo. Para acessar o arquivo de índice \(i\) (base 0),
o descompressor precisa decodificar todo o prefixo anterior mais o próprio
arquivo. Com \(n\) arquivos de tamanho \(f\), taxa de descompressão \(D\) e
latência de seek \(s\):

\[
L_{\text{solido}}(i) = s + \frac{(i+1)f}{D}, \qquad
L_{\text{bloco}} = s + \frac{f}{D},
\]

\[
\bar L_{\text{solido}} = s + \frac{(n+1)f}{2D}, \qquad
L_{\text{pior}} = s + \frac{nf}{D}, \qquad
G_{\text{pior}} = \frac{L_{\text{pior}}}{L_{\text{bloco}}}, \qquad
G_{\text{médio}} = \frac{\bar L_{\text{solido}}}{L_{\text{bloco}}}.
\]

No cenário \(n=100\), \(f=4\) MB, \(U=nf=400\) MB, \(D=80\) MB/s, \(s=5\) ms:
pior caso \(L_{\text{pior}}=5{,}005\) s contra \(L_{\text{bloco}}=0{,}055\) s
(ganho 91×); média \(\bar L=2{,}53\) s (ganho 46×). A contrapartida honesta é a
taxa de compressão cair de 4,0× (100 MB) para 3,2× (125 MB) em blocos
independentes: +25 MB (+25%) de armazenamento.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(n\) | número de arquivos (100) | \(\mathbb{N}_{>0}\) | arq. |
| \(f\) | tamanho de cada arquivo (4.000.000) | \(\mathbb{R}_{>0}\) | B |
| \(U=nf\) | total não comprimido (400.000.000) | \(\mathbb{R}_{>0}\) | B |
| \(D\) | throughput de descompressão (80.000.000) | \(\mathbb{R}_{>0}\) | B/s |
| \(s\) | latência de seek (0,005) | \(\mathbb{R}_{\ge0}\) | s |
| \(i\) | índice do arquivo pedido (\(0\le i<n\)) | \(\mathbb{N}\) | — |
| \(L_{\text{solido}}(i)\) | latência no arquivo sólido | \(\mathbb{R}_{>0}\) | s |
| \(L_{\text{bloco}}\) | latência com bloco independente | \(\mathbb{R}_{>0}\) | s |
| \(C_{\text{solido}},C_{\text{bloco}}\) | tamanho comprimido | \(\mathbb{R}_{>0}\) | B |

### Hipóteses

- **H1:** o arquivo sólido é um único bloco comprimido; não há checkpoint interno
  que permita iniciar a descompressão no meio do fluxo.
- **H2:** descompressão é linear a \(D=80\) MB/s depois do seek de 5 ms; o arquivo
  alvo também precisa ser descomprimido para ser lido.
- **H3:** a variante em blocos independentes permite seek direto ao bloco do
  arquivo, descomprimindo apenas \(f\) bytes, ao custo de taxa 3,2× em vez de 4,0×.
- **H4:** acessos são uniformes sobre os índices; a média é a média aritmética
  das latências dos 100 arquivos.

### Cenas exatas

1. **Pior caso sólido (\(i=99\)):** \(0{,}005+100\cdot4/80=5{,}005\) s.
2. **Média sólida:** \(0{,}005+(101/2)\cdot4/80=2{,}53\) s.
3. **Bloco independente:** \(0{,}005+4/80=0{,}055\) s.
4. **Ganhos:** pior 91×, médio 46×; 20 leituras médias: 50,6 s → 1,1 s.
5. **Custo de armazenamento:** 100 MB → 125 MB (+25 MB, +25%).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, derivação, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: soma das latências, média \((n+1)f/(2D)\), ganhos 91 e 46, custo +25 MB; Z3: \(\bar L\le L_{\text{pior}}\) e ganho ≥1 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.300 cenários aleatórios e fronteiras \(n=1\), \(s=0\), razões de compressão |
| L5 | `verify_axia.py` | `axia/testes/b0093_solid_seek.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 5,005 s → 0,055 s (91×), custo +25 MB; 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria |

## Mecanismo

`axia/testes/b0093_solid_seek.ax` define `lat_solido(i)`, percorre os 100
arquivos em laço somando latências e capturando o pior caso, compara com as
fórmulas fechadas de média e pior caso, calcula os ganhos 91× e 46× e o custo
de compressão (100 MB → 125 MB). `src/mecanismo.ax` acumula o prefixo byte a byte
(400.000.000 B) e soma as latências de seek+descompressão dos 100 arquivos,
confirmando pior 5,005 s, média 2,53 s e ganho de 91× contra 0,055 s do bloco
independente. O mecanismo é a mudança de representação de arquivo sólido para
blocos independentes indexados; a perda de taxa de compressão é medida.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: substituir o fluxo sólido único por blocos
independentes com índice de offsets derruba a latência de busca de 5,005 s
(pior) / 2,53 s (média) para 0,055 s — 91× e 46× — pagando +25% de espaço
(100 → 125 MB) de forma explícita e contabilizada.
