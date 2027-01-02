# B-0023 — Parede de Velocidade e Fila Única de SSDs SATA III (Limite AHCI ~550 MB/s / QD32)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Parede de Velocidade e Fila Única de SSDs SATA III (Limite AHCI ~550 MB/s / QD32)

### Natureza da afirmação

Um SSD SATA III opera sobre 6 Gb/s com codificação 8b/10b, o que fixa o teto
do fio em \(600\) MB/s. O protocolo AHCI e a NAND sustentam \(550\) MB/s por
porta, e a fila única de comandos com profundidade \(QD=32\), blocos de
\(4\) KiB e latência de \(200\,\mu s\) entrega \(QD\cdot b / L\) bytes por
segundo. O tempo efetivo por porta é o mínimo dos três tetos; para sustentar
\(550\) MB/s a latência máxima admissível é \(L_{max}=QD\cdot b / 550\) MB/s.
Como o limite é por porta (fila única e enlace único), um pager out-of-core
listrado em \(P\) portas soma \(P\cdot 550\) MB/s sem violar nenhum teto
individual.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| \(r\) | taxa de sinalização SATA III | \(\mathbb{R}_{>0}\) | bit/s | \(6\times10^9\) |
| \(\eta\) | eficiência de linha 8b/10b | \((0,1]\) | — | \(8/10\) |
| \(B_{wire}=r\eta/8\) | banda bruta no fio | \(\mathbb{R}_{>0}\) | B/s | \(600\times10^6\) |
| \(B_{ahci}\) | teto sustentado AHCI/NAND por porta | \(\mathbb{R}_{>0}\) | B/s | \(550\times10^6\) |
| \(QD\) | profundidade da fila de comandos | \(\mathbb{N}_{\ge1}\) | — | \(32\) |
| \(b\) | tamanho do bloco de I/O | \(\mathbb{R}_{>0}\) | B | \(4096\) |
| \(L\) | latência por operação NAND | \(\mathbb{R}_{>0}\) | s | \(2\times10^{-4}\) |
| \(B_{fila}=QD\cdot b/L\) | banda entregue pela fila | \(\mathbb{R}_{>0}\) | B/s | \(655{,}36\times10^6\) |
| \(B_{ef}\) | banda efetiva por porta | \(\mathbb{R}_{>0}\) | B/s | \(550\times10^6\) |
| \(P\) | número de portas listradas | \(\mathbb{N}_{\ge1}\) | — | \(4\) |
| \(T\) | tempo para transferir \(C=64\) MiB | \(\mathbb{R}_{>0}\) | s | — |

### Equações e modelo

\[
B_{wire}=\frac{r\,\eta}{8},\qquad B_{fila}=\frac{QD\cdot b}{L},\qquad
B_{ef}=\min(B_{wire},\,B_{ahci},\,B_{fila}).
\]

\[
L_{max}=\frac{QD\cdot b}{B_{ahci}},\qquad
B_{strip}=P\cdot B_{ef},\qquad
T_{single}=\frac{C}{B_{ef}},\qquad
T_{strip}=\frac{C}{B_{strip}}=\frac{T_{single}}{P}.
\]

Com os valores do cenário: \(B_{wire}=600\) MB/s, \(B_{fila}=655{,}36\) MB/s,
\(B_{ef}=550\) MB/s, \(L_{max}=238{,}3127\,\mu s > 200\,\mu s\),
\(B_{strip}=2{,}2\) GB/s, \(T_{single}=122{,}016\) ms,
\(T_{strip}=30{,}504\) ms e ganho \(P=4\).

### Hipóteses

- **H1:** o enlace SATA III é ponto a ponto e exclusivo de cada porta; não há
  compartilhamento de fio entre portas distintas.
- **H2:** \(QD\) comandos ficam em voo simultaneamente e a fila é única por
  porta (AHCI), com latência constante \(L\) por operação.
- **H3:** o teto de \(550\) MB/s por porta (controladora/protocolo/NAND) é
  independente da carga e não é violado pelo escalonamento.
- **H4:** a distribuição listrada dos blocos entre as \(P\) portas é
  balanceada (blocos múltiplos de \(P\), round-robin).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | Identidades de \(B_{wire}\), \(B_{fila}\), \(L_{max}\), \(B_{ef}=\min\), ganho \(P\) via SymPy/Z3 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via (racional vs mpmath) + bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios, varredura de latência 50–400 µs, portas 1–16 e over-claims |
| L5 | `verify_axia.py` | `axia/testes/b0023_sata_ahci.ax` e `src/mecanismo.ax` reais compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 550 MB/s (1 porta) vs 2,2 GB/s (4 portas, 4x), 122,016 → 30,504 ms |
| L7 | `verify_regression.py` | Regressão do ledger e das barreiras (camada de auditoria) |

## Mecanismo

O teste real `axia/testes/b0023_sata_ahci.ax` calcula, em funções e laços
Axia, a banda do fio (\(6\,\text{Gb/s}\cdot 8/10/8=600\) MB/s), a banda da
fila em QD32 (\(32\cdot4096/200\,\mu s=655{,}36\) MB/s), o efetivo por porta
(\(\min(600,550,655{,}36)=550\) MB/s) e a latência limite
(\(238{,}31\,\mu s\)). Em seguida conta deterministicamente
\(4096\) blocos de \(16\) KiB distribuídos em \(4\) portas (\(1024\) por
porta), totalizando \(64\) MiB, e calcula os tempos de porta única e do pager
listrado, com ganho \(4\times\). Todos os valores são fixados bit a bit com
`bits_f64(...)` e conferidos por `afirmar`.

O mecanismo `src/mecanismo.ax` implementa o pager listrado: quatro portas
`contar_faixa(4096, p)` (função com laço e condição modular) confirmam
\(1024\) blocos por porta; o agregado \(4\times550\) MB/s = \(2{,}2\) GB/s
reduz o tempo de \(64\) MiB de \(122{,}016\) ms para \(30{,}504\) ms, mantendo
cada porta exatamente no teto AHCI de \(550\) MB/s. Nada de mock: ambos os
programas são compilados pelo compilador nativo Axia e executados com
asserções.

### Classificação honesta

`VERIFIED_BROKEN`: a parede de uma única fila SATA III é quebrada de frente
para esta carga pelo pager listrado em \(4\) portas (\(4\times\) em contadores
e tempos exatos), mas o teto físico por porta (\(B_{ef}\le\min(B_{wire},
B_{ahci},B_{fila})=550\) MB/s) permanece intacto e é explicitamente
respeitado em cada porta.
