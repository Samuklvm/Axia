# B-0038 — Overhead de Duplo Buffering na RAM em Prefetch Assíncrono de Camadas

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Overhead de Duplo Buffering na RAM em Prefetch Assíncrono de Camadas

### Natureza da afirmação

Prefetch assíncrono de camadas usa dois buffers (um em uso pela CPU, outro em
transferência pelo disco), dobrando a RAM ocupada em relação ao buffer único.
Para \(N\) camadas de \(L\) bytes, orçamento de RAM \(B\), tempo de I/O por
camada \(t_{\text{io}}=L/R_D\) e tempo de computação \(t_{\text{cpu}}\):

\[
\text{RAM}_{\text{serial}}=L,\qquad
\text{RAM}_{\text{duplo}}=2L\le B,\qquad
\text{overhead}=\frac{2L-L}{L}=100\%,
\]

\[
T_1=N(t_{\text{io}}+t_{\text{cpu}}),\qquad
T_2=t_{\text{io}}+(N-1)\max(t_{\text{io}},t_{\text{cpu}})+t_{\text{cpu}},
\]

\[
G=\frac{T_1}{T_2},\qquad L_{\max}=\frac{B}{2},\qquad
\text{fator}=2.
\]

A condição de viabilidade é \(L\le B/2\); um terceiro buffer exigiria \(3L\le B\).
A ocupação da CPU no regime limitado por I/O é \(\rho=t_{\text{cpu}}/t_{\text{io}}\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(L\) | bytes por camada | \(100\,663\,296\) (96 MiB) | B |
| \(N\) | número de camadas | \(24\) | camadas |
| \(B\) | orçamento de RAM | \(268\,435\,456\) (256 MiB) | B |
| \(R_D\) | banda do disco | \(500\times10^6\) | B/s |
| \(t_{\text{io}}=L/R_D\) | tempo de I/O por camada | \(0{,}201326592\) | s |
| \(t_{\text{cpu}}\) | tempo de computação por camada | \(0{,}15\) | s |
| \(T_1\) | tempo serial com buffer único | \(\mathbb{R}_{>0}\) | s |
| \(T_2\) | tempo com duplo buffer assíncrono | \(\mathbb{R}_{>0}\) | s |
| \(G\) | speedup do pipeline | \(\mathbb{R}_{\ge1}\) | — |
| \(\rho\) | ocupação da CPU | \([0,1]\) | — |
| \(L_{\max}=B/2\) | maior camada que cabe no buffer duplo | \(134\,217\,728\) (128 MiB) | B |

### Hipóteses

- **H1:** o pipeline tem exatamente dois buffers de \(L\) bytes; não há cópia
  intermediária, compressão de camada nem buffer de terceiros.
- **H2:** o disco entrega \(R_D=500\) MB/s de forma sustentada e a CPU leva
  \(t_{\text{cpu}}=0{,}15\) s por camada, com I/O e CPU sobreponíveis.
- **H3:** o orçamento \(B=256\) MiB é rígido; se \(2L>B\), o duplo buffer não é
  viável e o sistema cai para buffer único.
- **H4:** a primeira camada precisa ser carregada antes de qualquer computação e
  a última computação ocorre depois do último I/O.

### Cena exata e camadas de verificação

\(t_{\text{io}}=100\,663\,296/500\,000\,000=0{,}201326592\) s >
\(t_{\text{cpu}}=0{,}15\) s, logo o pipeline é limitado por I/O.
\(T_1=24(0{,}201326592+0{,}15)=8{,}431838208\) s;
\(T_2=0{,}201326592+23\cdot0{,}201326592+0{,}15=4{,}981838208\) s;
\(G=1{,}692515\ldots\). RAM dupla \(=201\,326\,592\) B (192 MiB), folga de
\(67\,108\,864\) B (64 MiB) e overhead de 100%; buffer triplo
\(=301\,989\,888\) B (288 MiB) excede o orçamento. \(\rho=0{,}745058\ldots\).

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas de pipeline/RAM, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(T_1,T_2,G\), viabilidade \(2L\le B\), \(L_{\max}\) |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo e dupla via; bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 combinações \(N,L,B,t_{\text{io}},t_{\text{cpu}}\) e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0038_double_buffer.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 3 execuções idênticas e bits fixos vs mpmath |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0038_double_buffer.ax` soma em Axia real os 24 passos seriais,
calcula o pipeline com duplo buffer, verifica os 192 MiB de RAM, a folga de
64 MiB, a rejeição do buffer triplo e fixa os bits f64. `src/mecanismo.ax` varre
quatro tamanhos de camada (64, 96, 128 e 160 MiB) contra o orçamento de 256 MiB:
três cabem no buffer duplo, o máximo é \(L_{\max}=128\) MiB e o caso de 96 MiB
mantém o ganho de 1,6925×. O custo honesto é o dobro de RAM; acima de 128 MiB
por camada o ganho não é acessível sem reduzir a camada ou aumentar a RAM.

### Classificação honesta

`VERIFIED_BROKEN`: o overhead é limitado e usado de forma explícita — o duplo
buffer custa 100% de RAM adicional, mas entrega 1,6925× de speedup quando
\(L\le B/2\); a condição de viabilidade e a queda para buffer único são
declaradas sem esconder o custo.
