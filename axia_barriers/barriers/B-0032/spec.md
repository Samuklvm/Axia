# B-0032 — Starvation de CPU por Compressão de Memória em Hardware Fraco (zRAM CPU Ceiling)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Starvation de CPU por Compressão de Memória em Hardware Fraco (zRAM CPU Ceiling)

### Natureza da afirmação

zRAM comprime páginas na própria RAM para ampliar a capacidade lógica. Em hardware
fraco, o custo de compressão cresce com a razão e pode saturar a CPU antes de a
capacidade extra aliviar a pressão de memória. O modelo adota páginas de \(P=4096\) B,
CPU de um núcleo a \(f=1{,}2\times10^9\) Hz e custo por página \(c(r)=P(5+2r)\)
ciclos para razão \(r\ge1\). A vazão sustentável em bytes comprimidos por segundo é

\[
T(r)=\frac{f}{c(r)}P=\frac{f}{5+2r}\ \text{B/s},\qquad
U(r,D)=\frac{D(5+2r)}{f},\qquad
R_{\mathrm{req}}=\frac{W}{M_{\mathrm{fis}}}.
\]

A demanda \(D\) só é atendida se \(U(r,D)\le1\), ou equivalentemente
\(r\le R_{\max}(D)=\frac{1}{2}(f/D-5)\). A capacidade lógica é
\(M_{\log}=M_{\mathrm{fis}}r\).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(P\) | tamanho da página | \(4096\) | B |
| \(f\) | frequência da CPU fraca | \(1{,}2\times10^9\) | Hz (ciclos/s) |
| \(r\) | razão de compressão | \(\mathbb{R}_{\ge1}\) | — |
| \(c(r)=P(5+2r)\) | ciclos para comprimir uma página | \(\mathbb{R}_{>0}\) | ciclos |
| \(T(r)=f/(5+2r)\) | vazão máxima de entrada | \(\mathbb{R}_{>0}\) | B/s |
| \(M_{\mathrm{fis}}\) | RAM física | \(256\) MiB | B |
| \(W\) | working set | \(640\) MiB | B |
| \(R_{\mathrm{req}}=W/M_{\mathrm{fis}}\) | razão necessária para caber | \(2{,}5\) | — |
| \(D\) | demanda de escrita comprimida | \(140\times10^6\) | B/s |
| \(U(r,D)\) | utilização da CPU | \(\mathbb{R}_{\ge0}\) | — |
| \(R_{\max}(D)\) | maior razão que a CPU sustenta | \(\mathbb{R}_{>0}\) | — |

### Hipóteses

- **H1:** todas as páginas têm \(P=4096\) B; metadados do zRAM são desprezados.
- **H2:** o custo de compressão é linear na razão, \(c(r)=P(5+2r)\), sem acelerador.
- **H3:** a CPU é um único núcleo de \(1{,}2\) GHz dedicado à compressão.
- **H4:** a demanda é estacionária em \(D=140\) MB/s e a memória física é \(256\) MiB.

### Cena exata e camadas de verificação

Para \(W=640\) MiB e \(M_{\mathrm{fis}}=256\) MiB, \(R_{\mathrm{req}}=2{,}5\). Nesse
ponto \(c(2{,}5)=40\,960\) ciclos/página e \(T(2{,}5)=120\) MB/s. A demanda de
\(140\) MB/s exige \(1{,}4\times10^9\) ciclos/s contra \(1{,}2\times10^9\):
\(U=7/6\), déficit de \(1/7\approx14{,}2857\%\). A maior razão compatível com a
CPU é \(R_{\max}=(1{,}2\times10^9/140\times10^6-5)/2=1{,}785714\ldots<2{,}5\).
Um lote de 256 páginas custa \(10\,485\,760\) ciclos e termina depois da chegada
seguinte.

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, equações, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(T\), \(c(r)\), \(U\), \(R_{\max}\), limiar de saturação e cena |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via; bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios/fronteira de \(f,r,D,P\) e cotas |
| L5 | `verify_axia.py` | `axia/testes/b0032_zram_cpu.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 3 execuções idênticas, bits fixos vs referência de 100 dígitos |
| L7 | `verify_regression.py` | Regressão global e auditoria independente (a cargo do auditor) |

## Mecanismo

O teste `axia/testes/b0032_zram_cpu.ax` calcula em Axia real a capacidade lógica,
os ciclos por página, a vazão máxima, o déficit e a razão máxima sustentável,
simula um lote de 256 páginas e fixa os bits f64 das grandezas principais. O
mecanismo `src/mecanismo.ax` implementa a política que quebra a starvation para
dados reais: páginas zero são deduplicadas sem compressão e páginas
incompressíveis são gravadas cruas após uma sondagem barata de 2.048 ciclos.
Em uma amostra de 8 páginas (4 zero, 2 compressivas, 2 cruas), o custo cai de
\(8\times40\,960=327\,680\) para \(2\times40\,960+2\times2\,048=86\,016\) ciclos,
economia exata de \(73{,}75\%\), sem esconder o teto: para páginas genuinamente
compressivas e demanda acima de \(120\) MB/s, a CPU continua limitando a razão.

### Classificação honesta

`VERIFIED_BROKEN`: a barreira é um teto de engenharia real, quebrado de frente
para páginas zero/incompressíveis pelo bypass barato (73,75% menos ciclos no
lote-teste), mas o limite \(U(r,D)\le1\) permanece explícito e é respeitado para
o fluxo compressivo.
