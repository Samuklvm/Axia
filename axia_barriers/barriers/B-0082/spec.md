# B-0082 — Imposto de Cópia Dupla em I/O Buffered vs O_DIRECT

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Imposto de Cópia Dupla em I/O Buffered vs O_DIRECT

### Natureza da afirmação

Numa leitura de \(S\) bytes, o caminho buffered do sistema operacional
copia os dados do dispositivo para o page cache e depois do page cache para
o buffer do usuário — duas cópias de memória, além da transferência do
disco. O caminho `O_DIRECT` faz DMA diretamente ao buffer do usuário, com
apenas uma cópia de memória. Com banda de disco \(D\) e banda de cópia de
memória \(M\),

\[
T_{\text{buf}} = \frac{S}{D} + 2\frac{S}{M}, \qquad
T_{\text{dir}} = \frac{S}{D} + \frac{S}{M},
\]

\[
G = \frac{T_{\text{buf}}}{T_{\text{dir}}}
  = \frac{M + 2D}{M + D} \in (1,2), \qquad
\tau = \frac{2S/M}{T_{\text{buf}}}
     = \frac{2D}{M + 2D} \in (0,1).
\]

A banda efetiva é \(B_{\text{ef}} = S/T\): buffered
\(B_{\text{ef,buf}} = DM/(M+2D)\), direto
\(B_{\text{ef,dir}} = DM/(M+D)\). O tráfego de memória do buffered é \(2S\)
contra \(S\) do direto, e \(T_{\text{buf}}-T_{\text{dir}}=S/M\).

No cenário exato, \(S = 256\,\text{MiB} = 268\,435\,456\) B,
\(D = 3{,}2\times10^9\) B/s e \(M = 12{,}8\times10^9\) B/s
(\(M/D = 4\)). Então \(T_{\text{disk}} = S/D = 0{,}08388608\) s
(83,88608 ms), \(T_{\text{copy}} = S/M = 0{,}02097152\) s (20,97152 ms),
\(T_{\text{buf}} = T_{\text{disk}} + 2T_{\text{copy}} = 0{,}12582912\) s
(125,82912 ms), \(T_{\text{dir}} = T_{\text{disk}} + T_{\text{copy}} =
0{,}1048576\) s (104,8576 ms), \(G = 6/5 = 1{,}2\times\) e
\(\tau = 1/3\). As bandas efetivas são
\(B_{\text{ef,buf}} = 6{,}4/3\;\text{GB/s} \approx 2{,}1333\) GB/s e
\(B_{\text{ef,dir}} = 2{,}56\) GB/s; o tráfego buffered é 512 MiB
(536 870 912 B) contra 256 MiB.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | tamanho da leitura (256 MiB = 268.435.456) | \(\mathbb{R}_{>0}\) | B |
| \(D\) | banda do disco (\(3{,}2\times10^9\)) | \(\mathbb{R}_{>0}\) | B/s |
| \(M\) | banda de cópia de memória (\(12{,}8\times10^9\)) | \(\mathbb{R}_{>0}\) | B/s |
| \(T_{\text{disk}}=S/D\) | tempo de disco (83,88608 ms) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{copy}}=S/M\) | tempo de uma cópia (20,97152 ms) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{buf}}\) | tempo buffered com 2 cópias (125,82912 ms) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{dir}}\) | tempo O_DIRECT com 1 cópia (104,8576 ms) | \(\mathbb{R}_{>0}\) | s |
| \(G=T_{\text{buf}}/T_{\text{dir}}\) | ganho do O_DIRECT (6/5 = 1,2) | \((1,2)\) | — |
| \(\tau=(2S/M)/T_{\text{buf}}\) | imposto de cópia (1/3) | \((0,1)\) | — |
| \(B_{\text{ef,buf}}=S/T_{\text{buf}}\) | banda efetiva buffered (2,1333 GB/s) | \(\mathbb{R}_{>0}\) | B/s |
| \(B_{\text{ef,dir}}=S/T_{\text{dir}}\) | banda efetiva direta (2,56 GB/s) | \(\mathbb{R}_{>0}\) | B/s |
| \(\text{Tr}_{\text{buf}}=2S\) | tráfego de memória buffered (512 MiB) | \(\mathbb{R}_{>0}\) | B |

### Hipóteses

- **H1:** a leitura é sequencial e grande o bastante (256 MiB divididos em
  64 blocos de 4 MiB) para amortizar latências de busca; o tempo de disco é
  \(S/D\).
- **H2:** cada cópia de memória custa \(S/M\), com \(M=12{,}8\) GB/s, e as
  cópias são estritamente aditivas ao tempo de disco; buffered faz 2
  cópias, `O_DIRECT` faz 1.
- **H3:** o tráfego de memória contabilizado é \(2S\) no buffered e \(S\)
  no direto, sem writeback ou página suja extra.
- **H4:** o cenário é determinístico e o modelo de contadores é exato; não
  há cache hit nem sobreposição oculta entre disco e cópia.

### Cenas exatas

1. **Buffered:** \(T_{\text{buf}}=125{,}82912\) ms, imposto de cópia
   \(1/3\), 512 MiB de tráfego, banda efetiva
   \(6{,}4/3\approx2{,}1333\) GB/s.
2. **O_DIRECT:** \(T_{\text{dir}}=104{,}8576\) ms, ganho \(1{,}2\times\),
   banda efetiva \(2{,}56\) GB/s, tráfego 256 MiB (metade).
3. **Regimes:** \(D/M\to0\) (disco domina) \(\Rightarrow G\to1\);
   \(D=M\Rightarrow G=1{,}5\); \(D/M\to\infty\) (cópias dominam)
   \(\Rightarrow G\to2\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(G=(M+2D)/(M+D)\in(1,2)\), \(\tau=2D/(M+2D)\in(0,1)\), \(B_{\text{ef}}\), cena 6/5 e 1/3 exatos |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios \((S,D,M)\), regimes extremos e tentativas de \(G\ge2\) ou buffered mais rápido |
| L5 | `verify_axia.py` | `axia/testes/b0082_io_double_copy.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 64 blocos de 4 MiB em laço, buffered 125,82912 ms vs O_DIRECT 104,8576 ms, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia real `axia/testes/b0082_io_double_copy.ax` divide a leitura
em 64 blocos de 4 MiB e percorre o laço somando `lidos`, `t_disk` e as
cópias de memória dos dois caminhos (`copias_buf` com fator 2 e
`copias_dir` com fator 1). Afirma `lidos == s`, que buffered copia o dobro,
\(T_{\text{buf}}\), \(T_{\text{dir}}\), \(G\approx1{,}2\),
\(\tau\approx1/3\), tráfego \(2\times\), \(T_{\text{dir}}<T_{\text{buf}}\) e
as bandas efetivas (2,56 GB/s e 2,1333 GB/s), fixando os bits f64 na linha
`BITS`. O `src/mecanismo.ax` repete o laço de 64 blocos, calcula
\(G\), \(\tau\), \(T_{\text{buf}}\) e \(T_{\text{dir}}\), afirma
\(1{,}199<G<1{,}201\), \(0{,}333<\tau<0{,}334\) e \(T_{\text{dir}}<T_{\text{buf}}\),
e imprime os bits na linha `MECANISMO`. O `O_DIRECT` elimina uma das duas
cópias de memória; a transferência de disco e a cópia DMA restante
permanecem.

### Classificação honesta

`VERIFIED_BROKEN`: a cópia dupla do I/O buffered é quebrada de frente por
`O_DIRECT` alinhado, com ganho de \(1{,}2\times\) e remoção de 1/3 do tempo
total (metade do tráfego de memória) medidos em contadores exatos. O
modelo respeita o teto físico: o O_DIRECT ainda paga \(S/D + S/M\) e a
banda efetiva nunca alcança \(D\).
