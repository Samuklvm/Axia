# B-0083 — Latência de Saída de Estados APST em SSDs NVMe

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Latência de Saída de Estados APST em SSDs NVMe

### Natureza da afirmação

Com Autonomous Power State Transition (APST), um SSD NVMe pode entrar em
estados de baixo consumo (por exemplo PS4) após ociosidade. Cada transição
de saída custa \(L_{\text{exit}}\) e precisa ser paga antes de atender I/O.
Se um lote de \(K\) operações de serviço \(t_{\text{io}}\) compartilha uma
única saída de estado, a latência amortizada por I/O é

\[
L(K) = t_{\text{io}} + \frac{L_{\text{exit}}}{K}, \qquad
K \ge 1, \qquad
\tau(K) = \frac{L_{\text{exit}}/K}{L(K)}
        = \frac{L_{\text{exit}}}{K\,t_{\text{io}} + L_{\text{exit}}}.
\]

A latência decresce estritamente com \(K\):
\(dL/dK = -L_{\text{exit}}/K^2 < 0\). O ponto de equilíbrio em que a saída
amortizada iguala o tempo de serviço é

\[
K^* = \frac{L_{\text{exit}}}{t_{\text{io}}}, \qquad
L(K^*) = 2\,t_{\text{io}}, \qquad
\tau(K^*) = \frac{1}{2}, \qquad
G = \frac{L(1)}{L(K^*)} = \frac{K^*+1}{2}.
\]

Além disso, \(\tau(K)\le 1/2 \iff K\ge K^*\). No cenário exato,
\(t_{\text{io}} = 100\,\mu\text{s} = 10^{-4}\) s e
\(L_{\text{exit}} = 12\,\text{ms} = 0{,}012\) s, logo
\(K^* = 0{,}012/10^{-4} = 120\). Sem lote (\(K=1\)):
\(L(1) = 12{,}1\) ms, \(\tau(1) = 120/121 \approx 0{,}991735537\)
(99,17% do tempo é saída de estado) e \(1/L(1) = 10\,000/121 \approx
82{,}6446\) IOPS. Com \(K=120\): \(L(120) = 100\,\mu\text{s} +
12\,\text{ms}/120 = 200\,\mu\text{s} = 0{,}0002\) s,
\(\tau(120) = 1/2\), \(1/L(120) = 5000\) IOPS e
\(G = 12{,}1/0{,}2 = 60{,}5 = 121/2\). O lote \(K=119\) ainda tem
\(12\,\text{ms}/119 \approx 100{,}84\,\mu\text{s} > t_{\text{io}}\), ou
seja \(\tau(119)>1/2\); 120 é o menor inteiro que atinge a paridade.
O custo total do lote é \(K\,t_{\text{io}} + L_{\text{exit}} = 24\) ms
para 120 I/Os.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(t_{\text{io}}\) | tempo de serviço de uma I/O (100 µs = \(10^{-4}\)) | \(\mathbb{R}_{>0}\) | s |
| \(L_{\text{exit}}\) | latência de saída do estado APST (12 ms = 0,012) | \(\mathbb{R}_{>0}\) | s |
| \(K\) | lote de I/Os por transição | \(\mathbb{N}_{\ge1}\) | — |
| \(L(K)=t_{\text{io}}+L_{\text{exit}}/K\) | latência amortizada por I/O | \(\mathbb{R}_{>0}\) | s |
| \(\tau(K)\) | fração da latência gasta na saída | \((0,1)\) | — |
| \(K^*=L_{\text{exit}}/t_{\text{io}}\) | lote de equilíbrio (120) | \(\mathbb{R}_{>0}\) | — |
| \(\tau(K^*)=1/2\) | imposto no equilíbrio | \(\mathbb{R}_{>0}\) | — |
| \(L(1)\) | latência sem lote (12,1 ms) | \(\mathbb{R}_{>0}\) | s |
| \(L(120)\) | latência com lote ótimo (200 µs) | \(\mathbb{R}_{>0}\) | s |
| \(G=L(1)/L(120)\) | ganho (60,5 = 121/2) | \(\mathbb{R}_{>1}\) | — |
| \(\text{IOPS}=1/L\) | taxa de I/Os por segundo | \(\mathbb{R}_{>0}\) | 1/s |

### Hipóteses

- **H1:** cada I/O de 4 KiB tem tempo de serviço \(t_{\text{io}}=100\,\mu\text{s}\)
  no estado ativo e a saída do estado de baixo consumo custa
  \(L_{\text{exit}}=12\) ms, paga uma vez por lote.
- **H2:** as \(K\) operações do lote enfileiram durante a saída e são
  atendidas em sequência sem outras bolhas; a latência média por I/O é
  \(t_{\text{io}} + L_{\text{exit}}/K\).
- **H3:** a taxa sustentável é \(1/L(K)\); o lote é reaberto a cada \(K\)
  I/Os, sem custo extra de entrada ou de transição.
- **H4:** \(K\) é inteiro positivo e o cenário é determinístico; não há
  compressão, cache ou paralelismo interno do SSD no modelo.

### Cenas exatas

1. **Sem lote (\(K=1\)):** \(L(1)=12{,}1\) ms,
   \(\tau=120/121\approx99{,}1736\%\), 82,6446 IOPS.
2. **Lote ótimo (\(K=120\)):** \(L(120)=200\,\mu\text{s}\),
   \(\tau=1/2=50\%\), 5000 IOPS, ganho \(60{,}5\times\), custo do lote
   24 ms.
3. **Fronteira:** \(K=119\) tem \(\tau>1/2\) e \(L(119)>L(120)\);
   \(K=120\) atinge exatamente \(\tau=1/2\); \(K=121\) fica abaixo de
   50%.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(dL/dK<0\), \(K^*=L/t_{\text{io}}\), \(L(K^*)=2t_{\text{io}}\), \(\tau(K^*)=1/2\), \(\tau\le1/2\iff K\ge K^*\), cena 120/119/121 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios \((t_{\text{io}},L,K)\), monotonicidade, imposto em \((0,1)\), \(K^*\) e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0083_apst_exit_latency.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: busca do menor lote com saída ≤ serviço, baseline 12,1 ms vs lote 120 (200 µs), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia real `axia/testes/b0083_apst_exit_latency.ax` define
`latencia_por_io(t_io, l_exit, lote)` e busca em laço o menor `k` com
`l_exit / k <= t_io`, encontrando `k_estrela == 120`. Calcula as latências
para \(K=1\), \(119\) e \(120\), os impostos correspondentes, o ganho e as
IOPS, afirmando as faixas exatas (12,1 ms; 200 µs; 99,17%; 50%;
60,5×; 5000 IOPS; 82,64 IOPS) e que 119 é mais lento. Depois soma em laço
real 120 tempos de serviço (`total_lote`), acrescenta uma saída de estado
e confirma que o total do lote dividido por 120 reproduz a latência
amortizada; fixa os bits f64 na linha `BITS`. O `src/mecanismo.ax` repete
a busca do lote e o cálculo de ganho, latência e imposto, afirma
`k_estrela == 120`, \(60{,}49<G<60{,}51\),
\(0{,}499<\tau<0{,}501\) e imprime os bits do ganho, da latência, do
imposto e o inteiro 120 na linha `MECANISMO`.

### Classificação honesta

`VERIFIED_BROKEN`: o lote de \(K^*=120\) I/Os por transição quebra a parede
de latência de saída do APST, amortizando o imposto de 99,17% para 50% e
elevando a taxa de 82,64 para 5000 IOPS (ganho de 60,5×). O custo físico
não desaparece: a saída de 12 ms continua sendo paga integralmente a cada
lote e cada I/O ainda gasta pelo menos \(t_{\text{io}}=100\,\mu\text{s}\).
