# B-0090 — Parede de Parsing e Hidratação de Bundles JavaScript na Thread Principal

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Parede de Parsing e Hidratação de Bundles JavaScript na Thread Principal

### Natureza da afirmação

Na thread principal do navegador, o-orçamento por quadro a 60 fps é
\(B=1000/60\approx16{,}6667\) ms. Um bundle monolítico de \(S\) MB precisa ser
parseado a taxa \(R\) MB/s e seus \(C\) componentes hidratados a \(h\) ms cada,
antes de qualquer interação:

\[
T_0 = \frac{1000\,S}{R} + C\,h, \qquad
F_{\text{bloq}} = \frac{T_0}{B}, \qquad
T_{\text{chunk}}(K) = \frac{T_0}{K}.
\]

No cenário \(S=2{,}0\) MB, \(R=25\) MB/s, \(C=2500\), \(h=0{,}048\) ms:
parse 80 ms, hidratação 120 ms, \(T_0=200\) ms = exatamente 12 quadros
bloqueados numa única tarefa longa. Fatiar em \(K=20\) chunks dá 10 ms por chunk
(≤ 16,6667 ms; zero tarefas > 50 ms). Hidratação preguiçosa de \(1/5\) dos
componentes (500) reduz o trabalho inicial a \(80+24=104\) ms, ganho de
\(200/104=25/13\approx1{,}923\times\) no TTI; 96 ms continuam sendo executados
depois (custo honesto).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | tamanho do bundle JS (2,0) | \(\mathbb{R}_{>0}\) | MB |
| \(R\) | taxa de parse/compile (25) | \(\mathbb{R}_{>0}\) | MB/s |
| \(t_p=1000S/R\) | tempo de parsing (80) | \(\mathbb{R}_{>0}\) | ms |
| \(C\) | componentes a hidratar (2500) | \(\mathbb{N}_{>0}\) | comp. |
| \(h\) | custo de hidratação (0,048) | \(\mathbb{R}_{>0}\) | ms/comp. |
| \(t_h=Ch\) | tempo de hidratação (120) | \(\mathbb{R}_{>0}\) | ms |
| \(B=1000/60\) | orçamento de quadro | \(\mathbb{R}_{>0}\) | ms |
| \(K\) | número de chunks (20) | \(\mathbb{N}_{>0}\) | chunks |
| \(f\) | fração hidratada no 1º paint (1/5) | \(0<f\le1\) | — |
| \(T_{\text{lazy}}\) | \(t_p+Cfh\) (104) | \(\mathbb{R}_{>0}\) | ms |

### Hipóteses

- **H1:** parsing é linear em \(S\) a \(R=25\) MB/s e hidratação é linear em \(C\)
  a \(h=0{,}048\) ms, ambos na thread principal.
- **H2:** trabalho dividido em \(K\) chunks balanceados tem pico \(T_0/K\);
  chunks que cedem o event loop não somam bloqueio.
- **H3:** apenas \(f=1/5\) dos componentes é visível no primeiro paint; o restante
  é hidratado em ociosidade, sem desaparecer do custo total.
- **H4:** tarefa longa é definida como > 50 ms; o baseline tem 1 tarefa de 200 ms,
  o mecanismo tem 0.

### Cenas exatas

1. **Baseline:** 80 + 120 = 200 ms = 12 quadros de 60 fps bloqueados.
2. **Fatiado \(K=20\):** 200/20 = 10 ms/chunk; folga 6,6667 ms; 0 tarefas longas.
3. **Preguiçoso \(f=1/5\):** \(80+2500\cdot0{,}2\cdot0{,}048=104\) ms;
   ganho TTI 25/13; 96 ms diferidos.
4. **Chunk preguiçoso:** 104/20 = 5,2 ms por chunk inicial.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(T_0=200\), 12 quadros, chunk 10 ms, ganho 25/13, derivada \(-T_0/K^2\); Z3: chunks mínimos \(K\ge12\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.200 cenários aleatórios e fronteira de chunks |
| L5 | `verify_axia.py` | `axia/testes/b0090_js_hydration.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: bloqueio 200 ms → 10 ms/chunk; TTI 104 ms; 3 execuções |
| L7 | `verify_regression.py` | Regressão global e auditoria |

## Mecanismo

`axia/testes/b0090_js_hydration.ax` calcula parsing, hidratação, tarefa
monolítica e o laço de 20 chunks; conta em laço real os 500 componentes
iniciais (1 em cada 5) e o trabalho diferido de 96 ms, fixando bits f64.
`src/mecanismo.ax` simula em microssegundos inteiros 20 chunks balanceados de
4.000 us (parse) + 6.000 us (hidratação) = 10.000 us, verifica que o maior chunk
cabe no orçamento de 60 fps e calcula o TTI preguiçoso de 104.000 us. O mecanismo
é code-splitting + hidratação incremental/preguiçosa; o trabalho total de
hidratação completa permanece 200 ms.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: o modelo monolítico "parseia tudo e hidrata tudo
antes do primeiro paint" muda para chunks sob o orçamento de quadro mais
hidratação parcial com o restante diferido; o bloqueio máximo cai de 200 ms
para 10 ms e o TTI inicial de 200 para 104 ms, sem esconder os 96 ms diferidos.
