# B-0074 — Saturação de Malha Interconnect de SoC (AXI / ACE / CHI Fabric Bottleneck)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Saturação de Malha Interconnect de SoC (AXI / ACE / CHI Fabric Bottleneck)

### Natureza da afirmação

A malha de interconexão do SoC (AXI/ACE/CHI) transporta beats de \(b\) bytes a
uma frequência \(f\). Cada transação paga um ciclo de endereço/arbitragem
\(a\) além dos ciclos de dados. Transações de 1 beat desperdiçam metade da
capacidade: \(\text{cap}_1 = b f / (a + 1)\). Rajadas de \(B\) beats amortizam
o endereço: \(\text{cap}_B = b f B / (a + B)\). Quando a demanda agregada dos
masters supera a capacidade, a malha satura e o backlog cresce linearmente.
A barreira é a saturação por transações curtas — não um limite físico da
largura de banda bruta \(b f\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(b\) | bytes por beat (64) | \(\mathbb{R}_{>0}\) | B |
| \(f\) | frequência da malha (1 GHz) | \(\mathbb{R}_{>0}\) | Hz |
| \(a\) | ciclos de endereço por transação (1) | \(\mathbb{N}_{\ge1}\) | ciclos |
| \(B\) | beats por rajada AXI4 (4) | \(\mathbb{N}_{\ge1}\) | beats |
| \(D\) | demanda agregada (4 mestres × 12 GB/s = 48) | \(\mathbb{R}_{>0}\) | B/s |
| \(\text{cap}_1,\text{cap}_B\) | capacidade efetiva (32 / 51,2) | \(\mathbb{R}_{>0}\) | B/s |
| \(\rho = D/\text{cap}\) | utilização da malha (1,5 / 0,9375) | \(\mathbb{R}_{>0}\) | — |
| \(\text{tx}\) | taxa de transações \(D/(bB)\) | \(\mathbb{R}_{>0}\) | transações/s |
| \(\text{backlog}\) | \((D-\text{cap}_1)\Delta t\) em 1 ms (16 MB) | \(\mathbb{R}_{\ge0}\) | B |

### Equações e cenas exatas

\[
\text{cap}_1 = \frac{b f}{a+1}, \qquad
\text{cap}_B = \frac{b f B}{a+B}, \qquad
\frac{\text{cap}_B}{\text{cap}_1} = \frac{B(a+1)}{a+B}.
\]

Para \(a=1\): \(\text{cap}_1 = bf/2 = 32\) GB/s; \(\text{cap}_B = 4bf/5 =
51{,}2\) GB/s; razão \(8/5 = 1{,}6\). Com \(D = 48\) GB/s:
\(\rho_1 = 1{,}5\) (saturada; saída limitada a 32 GB/s e backlog de
\((48-32)\times10^{9}\times10^{-3} = 16\) MB em 1 ms); \(\rho_B = 48/51{,}2
= 15/16 = 0{,}9375\) (cabe, folga de 3,2 GB/s). Transações: \(750\times10^6\)/s
em beats simples vs \(187{,}5\times10^6\)/s em rajadas de 4 (4× menos).

### Hipóteses

- **H1:** o tempo por transação é \(a + B\) ciclos (sem turnaround adicional);
  todos os mestres compartilham a mesma malha e a demanda é aditiva.
- **H2:** rajadas respeitam o limite de 4 KiB do AXI4 e ficam alinhadas; a
  carga de 48 GB/s é sustentada e distribuída entre 4 mestres iguais.
- **H3:** acima de \(\rho=1\) a vazão entregue é \(\text{cap}\); abaixo, é \(D\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo de barramento, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy: razão de capacidades \(=2B/(1+B)\) e cenário exato; Z3: \(\text{cap}_B>\text{cap}_1\) para \(B>1\) e \(\text{cap}_B<bf\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via; bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.300 casos aleatórios (mestres, demanda, bursts 1..16) e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0074_fabric_saturation.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 32 → 51,2 GB/s, 4× menos transações |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0074_fabric_saturation.ax` modela a malha com 4 mestres que somam
48 GB/s em laço, calcula as capacidades efetivas para transação de 1 beat e
rajada de 4 beats, as utilizações, as taxas de transação, o backlog de 16 MB
em 1 ms e a folga de 3,2 GB/s do regime coalescido; afirma todos os valores
exatos e imprime `BITS`, `FABRIC` e `AXIA-OK`. `src/mecanismo.ax` acumula a
demanda dos 4 mestres em laço e verifica que a rajada AXI4 muda \(\rho\) de
1,5 para 0,9375, quebrando a saturação sem aumentar o clock nem a largura do
barramento. A largura bruta \(bf=64\) GB/s continua sendo o teto respeitado.

### Classificação honesta

`VERIFIED_BROKEN`: a saturação é um gargalo de protocolo/transação real,
quebrado pela coalescência em rajadas de 4 beats (capacidade efetiva 1,6×
maior e 4× menos transações). O teto físico de 64 GB/s da malha permanece e
não é ultrapassado.
