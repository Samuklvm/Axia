# B-0063 — Travamentos por Coleta de Lixo em Motores Gerenciados (Micro-Stutter de GC em C#/Script)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Travamentos por Coleta de Lixo em Motores Gerenciados (Micro-Stutter de GC em C#/Script)

### Modelo quantitativo

Motor a \(f=60\) Hz com \(F\) quadros, trabalho nominal \(t_{\text{nom}}\),
alocação gerida \(A\) por quadro, limiar Gen0 \(H_0\), conjunto vivo \(L_v\),
taxa de varredura \(R_s\) e custo fixo \(t_0\). O período entre coletas e a
pausa são:

\[
P = \left\lceil \frac{H_0}{A} \right\rceil, \qquad
K = \left\lfloor \frac{F}{P} \right\rfloor, \qquad
T_{\text{gc}} = t_0 + \frac{L_v}{R_s}.
\]

O quadro de coleta dura \(t_{\text{nom}} + T_{\text{gc}}\) e estoura o período
\(1/f\). A arena por quadro de \(M\) bytes reinicia em \(t_r\) O(1):

\[
t_{\text{arena}} = t_{\text{nom}} + t_r, \qquad
\text{pausa total} = K\,T_{\text{gc}}, \qquad
\text{footprint ratio} = H_0 / M.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Cenário | Unidade |
|---|---|---|---|
| \(F\) | quadros | 600 | — |
| \(t_{\text{nom}}\) | trabalho nominal por quadro | 0,0145 | s |
| \(A\) | alocação gerida por quadro | 786 432 (768 KiB) | B |
| \(H_0\) | limiar Gen0 | 25 165 824 (24 MiB) | B |
| \(L_v\) | conjunto vivo | 8 388 608 (8 MiB) | B |
| \(R_s\) | taxa de varredura | \(4\times10^9\) | B/s |
| \(t_0\) | pausa fixa | 0,0015 | s |
| \(M\) | arena por quadro | 1 048 576 (1 MiB) | B |
| \(t_r\) | reset da arena | 2 | µs |

### Hipóteses

- **H1:** a coleta dispara quando a alocação acumulada atinge \(H_0\) e o
  contador reinicia em zero.
- **H2:** a pausa \(T_{\text{gc}}\) soma ao quadro de coleta e não se sobrepõe
  ao trabalho nominal.
- **H3:** a arena comporta o pico de 768 KiB por quadro e seu reset custa 2 µs.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e unidades |
| L2 | `verify_symbolic.py` | \(P=32\), \(K=18\), \(T_{\text{gc}}=3{,}597152\) ms, quadro 18,097 ms > 1/60, arena 14,502 ms via SymPy/Z3 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios de alocação, limiares, pausas e quadros |
| L5 | `verify_axia.py` | `axia/testes/b0063_gc_microstutter.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A: 18 engasgos/pico 18,097 ms → 0 engasgos/pico 14,502 ms; arena 24× menor |
| L7 | `verify_regression.py` | Regressão global e auditoria (camada externa) |

## Mecanismo

`axia/testes/b0063_gc_microstutter.ax` simula 600 quadros quadro a quadro:
acumula 768 KiB, dispara coleta ao atingir 24 MiB (18 coletas, 18 quadros
acima de 16,667 ms, pico de 18,097152 ms, 64,749 ms de pausa acumulada,
55,26 fps no quadro de coleta). Em seguida simula a arena de 1 MiB com reset
de 2 µs por quadro: 600 resets, zero engasgos, pico de 14,502 ms, 1,2 ms totais
de reset, 75% de ocupação e heap 24× maior que a arena. `src/mecanismo.ax`
usa arena dupla de 2 MiB alternada por paridade e confirma 18 engasgos do GC
contra 0 da arena.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: substituir o GC rastreador por arena determinística
por quadro muda o modelo de vida dos objetos e elimina os 18 micro-travamentos
(18,097 → 14,502 ms de pico, 0% de quadros perdidos); o custo explícito é o
limite rígido de 1 MiB por quadro e o descarte integral no reset (sem
finalizadores nem objetos de vida longa nesse espaço).
