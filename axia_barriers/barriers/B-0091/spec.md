# B-0091 — Overhead de IPC e Serialização entre Processos em Motores Web (Mojo / Chromium)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Overhead de IPC e Serialização entre Processos em Motores Web (Mojo / Chromium)

### Natureza da afirmação

Motores web multiprocesso trocam mensagens entre renderer, browser e GPU via
IPC (Mojo). Cada mensagem de \(b\) bytes paga custo fixo \(c_f\) (troca de
contexto, roteamento, validação) mais cópia de serialização \(c_s b\):

\[
t_{\text{msg}} = c_f + c_s b, \qquad
T_{\text{base}} = n(c_f + c_s b),
\]

\[
T_{\text{batch}} = \left\lceil \frac{n}{g}\right\rceil c_f + n c_s b, \qquad
T_{\text{shm}} = \left\lceil \frac{n}{g_{\text{shm}}}\right\rceil (c_f + c_h).
\]

Com \(n=3000\) mensagens/quadro, \(b=4096\) B, \(c_f=2{,}5\,\mu\)s,
\(c_s=0{,}8\) ns/B: \(t_{\text{msg}}=5{,}7768\,\mu\)s,
\(T_{\text{base}}=17{,}3304\) ms > 16,6667 ms (excesso 0,6637 ms).
Agrupar 50 mensagens em 60 lotes reduz o fixo a 150 \(\mu\)s:
\(T_{\text{batch}}=9{,}9804\) ms (1,736×). Anéis de memória compartilhada
(60 handles de 0,5 \(\mu\)s, sem cópia do payload): \(T_{\text{shm}}=180\,\mu\)s
= 0,18 ms (96,28×). O custo de cópia \(n c_s b=9{,}8304\) ms do lote permanece
e é explicitamente contabilizado.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(n\) | mensagens por quadro (3000) | \(\mathbb{N}_{>0}\) | msg |
| \(b\) | payload por mensagem (4096) | \(\mathbb{N}_{>0}\) | B |
| \(c_f\) | custo fixo por mensagem (2,5) | \(\mathbb{R}_{>0}\) | \(\mu\)s |
| \(c_s\) | custo de serialização (0,0008 = 0,8 ns/B) | \(\mathbb{R}_{>0}\) | \(\mu\)s/B |
| \(g\) | fator de agrupamento (50) | \(\mathbb{N}_{>0}\) | msg/lote |
| \(c_h\) | custo de handle de memória compartilhada (0,5) | \(\mathbb{R}_{>0}\) | \(\mu\)s |
| \(T_{\text{base}},T_{\text{batch}},T_{\text{shm}}\) | tempos por quadro | \(\mathbb{R}_{>0}\) | ms |
| \(P=nb\) | payload total por quadro (12.288.000) | \(\mathbb{N}_{>0}\) | B |

### Hipóteses

- **H1:** o custo fixo domina mensagens pequenas e é pago por mensagem IPC
  individual; a serialização copia \(b\) bytes a \(c_s=0{,}8\) ns/B.
- **H2:** agrupar \(g=50\) mensagens em um lote Mantém o payload total \(P\)
  e paga apenas 60 custos fixos por quadro.
- **H3:** memória compartilhada elimina a cópia do payload, mas paga o custo
  fixo do IPC mais um handle de 0,5 \(\mu\)s por lote (sem cópia).
- **H4:** o quadro dura 16,6667 ms a 60 fps; não há custo de GPU ou de disco
  escondido no modelo.

### Cenas exatas

1. **Baseline:** \(3000\cdot5{,}7768=17.330,4\,\mu\)s = 17,3304 ms; excede 16,6667 ms em 0,6637 ms.
2. **Lotes de 50:** 60 lotes; fixo 150 \(\mu\)s + cópia 9.830,4 \(\mu\)s = 9,9804 ms (ganho 1,7364×).
3. **Memória compartilhada:** 60 handles × 3,0 \(\mu\)s = 180 \(\mu\)s = 0,18 ms (ganho 96,28×).
4. **Payload:** \(3000\cdot4096=12.288.000\) B/quadro; cópia economizada no SHM = 9,8304 ms.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, equações, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy: custos exatos racionais, ganhos 14442/8317 e 2407/25; Z3: orçamento e economias |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.200 casos aleatórios de agrupamento e orçamento |
| L5 | `verify_axia.py` | `axia/testes/b0091_mojo_ipc.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 17,3304 ms → 9,9804 ms → 0,18 ms; 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria |

## Mecanismo

`axia/testes/b0091_mojo_ipc.ax` calcula o custo por mensagem, o total de 3000
mensagens, o lote de 50 (60 lotes) e o anel de memória compartilhada (60
handles), com laços reais de 3000 e 60 iterações, contagem de 12.288.000 bytes
e bits f64 fixos. `src/mecanismo.ax` refaz a contabilidade em
deci-nanossegundos inteiros (25000 dns fixo, 8 dns/byte): 173.304.000 dns no
baseline, 99.804.000 dns em lotes e 1.800.000 dns em SHM, confirmando 60 lotes
e os ganhos. O mecanismo reduz o número de mensagens e elimina a cópia do
payload; o custo fixo por lote e o handle continuam pagos.

### Classificação honesta

`VERIFIED_BROKEN`: o overhead de IPC que estoura o quadro é quebrado de frente
para esta carga por agrupamento (1,736×) e memória compartilhada (96,28×), com
todos os custos fixos e de handle contabilizados; o piso de IPC por lote e a
serialização quando não há SHM permanecem como limites físicos reais.
