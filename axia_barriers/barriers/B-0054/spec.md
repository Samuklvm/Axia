# B-0054 — Latência DPC / ISR e Conflito de Interrupções em Drivers de Áudio e Vídeo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Latência DPC / ISR e Conflito de Interrupções em Drivers de Áudio e Vídeo

### Natureza da afirmação

Drivers de áudio e vídeo compartilham o mesmo núcleo para seus ISRs e DPCs
(Deferred Procedure Calls). Uma rajada de DPCs de GPU, NVMe, rede e USB pode
atrasar o serviço de áudio além do seu período de buffer, causando glitches
(audíveis como estalos/quedas). O atraso é um custo determinístico de
escalonamento de interrupções e afinidade de IRQ, não uma lei física: afinidade
de IRQ, MSI-X e divisão de rajadas reduzem a latência sem remover os drivers.

Modelo de um período de áudio \(T\), serviço do áudio \(a\), DPCs concorrentes
\(W=\sum_i d_i\) (GPU \(g\) incluso). No baseline tudo roda no mesmo núcleo e o
áudio espera \(W\); no mecanismo, os demais DPCs migram para outros \(k\)
núcleos e a rajada da GPU é fatiada em \(m\) lotes iguais:

\[
W = \sum_{i=1}^{n} d_i,\qquad
C_{\text{base}} = a + W,\qquad
U_{\text{base}} = \frac{C_{\text{base}}}{T},\qquad
F_{\text{base}} = T - C_{\text{base}},
\]

\[
C_{\text{axia}} = a,\qquad
U_{\text{axia}} = \frac{a}{T},\qquad
F_{\text{axia}} = T - a,\qquad
L_{\max} = \frac{g}{m},
\]

\[
G_C = \frac{C_{\text{base}}}{C_{\text{axia}}},\qquad
\Lambda_k = \frac{W}{k},\qquad
m = \left\lceil \frac{g}{d_{\text{chunk}}} \right\rceil.
\]

No cenário \(T=4{,}0\) ms (48 kHz, 192 amostras), \(a=0{,}25\) ms,
\(d=(2{,}8;\,0{,}6;\,0{,}45;\,0{,}3)\) ms, \(k=3\), \(m=4\):
\(W=4{,}15\) ms; \(C_{\text{base}}=4{,}40\) ms \(>T\) (prazo perdido, utilização
110%, folga \(-0{,}40\) ms); \(C_{\text{axia}}=0{,}25\) ms (utilização 6,25%,
folga \(3{,}75\) ms); maior lote de GPU \(L_{\max}=0{,}7\) ms (4× menor que
2,8 ms); demais DPCs em 3 núcleos \(=1{,}3833\ldots\) ms/núcleo; ganho de
conclusão \(G_C=4{,}40/0{,}25=17{,}6\times\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(T\) | período/buffer de áudio (4,0 ms; 192 amostras a 48 kHz) | \(\mathbb{R}_{>0}\) | ms |
| \(a\) | tempo de serviço do driver de áudio (0,25) | \(\mathbb{R}_{>0}\) | ms |
| \(d_i\) | DPCs concorrentes: GPU 2,8; NVMe 0,6; rede 0,45; USB 0,3 | \(\mathbb{R}_{>0}\) | ms |
| \(W\) | soma dos DPCs concorrentes (4,15) | \(\mathbb{R}_{>0}\) | ms |
| \(C\) | conclusão do áudio (4,40 → 0,25) | \(\mathbb{R}_{>0}\) | ms |
| \(U\) | utilização do núcleo \(C/T\) (1,10 → 0,0625) | \(\mathbb{R}_{>0}\) | — |
| \(F\) | folga \(T-C\) (\(-0{,}40\) → 3,75) | \(\mathbb{R}\) | ms |
| \(g\) | rajada de DPC da GPU (2,8) | \(\mathbb{R}_{>0}\) | ms |
| \(m\) | número de lotes da GPU (4) | \(\mathbb{N}_{\ge1}\) | — |
| \(L_{\max}\) | maior DPC após fatiamento (0,7) | \(\mathbb{R}_{>0}\) | ms |
| \(k\) | núcleos de destino dos demais DPCs (3) | \(\mathbb{N}_{\ge1}\) | — |
| \(\Lambda_k\) | carga por núcleo \(W/k=1{,}3833\ldots\) | \(\mathbb{R}_{>0}\) | ms |
| \(G_C\) | ganho de conclusão \(C_{\text{base}}/C_{\text{axia}}\) (17,6) | \(\mathbb{R}_{>1}\) | — |

### Cenário exato

- \(W = 2{,}8 + 0{,}6 + 0{,}45 + 0{,}3 = 4{,}15\) ms;
- \(C_{\text{base}} = 0{,}25 + 4{,}15 = 4{,}40\) ms \(> T = 4{,}0\) ms \(\Rightarrow U_{\text{base}}=1{,}10\), \(F_{\text{base}}=-0{,}40\) ms (glitch a cada período);
- \(C_{\text{axia}} = 0{,}25\) ms \(< 4{,}0\) ms \(\Rightarrow U_{\text{axia}}=0{,}0625\), \(F_{\text{axia}}=3{,}75\) ms;
- fatias da GPU: \(4\) lotes de \(2{,}8/4=0{,}7\) ms (soma preserva 2,8 ms);
- outros DPCs em 3 núcleos: \(4{,}15/3 = 83/60 = 1{,}383333\ldots\) ms/núcleo (34,58% de um período de 4 ms);
- ganho de conclusão do áudio: \(4{,}40/0{,}25 = 88/5 = 17{,}6\times\);
- a conclusão absoluta do áudio é 0,25 ms (não 17,6× menor que zero): os 4,4 ms de espera somem por isolamento, não por mágica.

### Hipóteses

- **H1:** o período do buffer de áudio é \(T=4{,}0\) ms e o serviço de áudio custa 0,25 ms; glitch ocorre se \(C>T\).
- **H2:** no baseline todos os DPCs rodam no mesmo núcleo do áudio, em ordem adversa (somam-se antes do serviço de áudio).
- **H3:** afinidade de IRQ + MSI-X move os outros DPCs para 3 núcleos dedicados, com carga \(W/3\) em cada um, sem preempção do núcleo de áudio.
- **H4:** a rajada de 2,8 ms da GPU é dividida em 4 DPCs de 0,7 ms (mesmo trabalho total), limitando a latência máxima de um único DPC.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: somas, frações 88/5, 1/16, 83/60, 7/10; Z3: condição de glitch \(a+W>T\), folga positiva e fatiamento |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 do teste Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios/fronteira com seed fixa atacando prazo, folga, soma de DPCs e afinidade |
| L5 | `verify_axia.py` | `axia/testes/b0054_dpc_isr.ax` e `src/mecanismo.ax` compilados/executados via `safe_runner` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: conclusão 4,40 → 0,25 ms (17,6×), DPC máx. 2,8 → 0,7 ms, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente exigidas pelo protocolo de 7 camadas |

## Mecanismo

O teste Axia real `axia/testes/b0054_dpc_isr.ax` soma os DPCs concorrentes
`[2.8, 0.6, 0.45, 0.3]` com `soma_outros(xs)` sobre `Lista[Real]`, calcula
conclusão base 4,40 ms, utilização 110%, folga negativa −0,40 ms, depois
fatia a rajada de GPU em 4 lotes de 0,7 ms num laço real que soma os lotes
(2,8 ms) e acompanha o maior lote, isola o áudio em 0,25 ms (utilização
6,25%, folga 3,75 ms), calcula a carga dos demais em 3 núcleos (1,3833 ms) e o
ganho de 17,6×. Afirma todas as fronteiras e imprime `BITS` com bits f64
determinísticos verificados contra mpmath de 100 dígitos. `src/mecanismo.ax`
reconstrói o cálculo e fixa os bits de conclusão base/Axia, utilização base,
utilização Axia, maior lote e ganho.

### Classificação honesta

`VERIFIED_BROKEN`: o isolamento de IRQ com MSI-X e o fatiamento da rajada de
GPU zeram a espera do áudio (conclusão 4,40 → 0,25 ms, 17,6×; utilização 110%
→ 6,25%; folga −0,40 → +3,75 ms) e reduzem o maior DPC de 2,8 para 0,7 ms
(4×). O trabalho não desaparece: os 4,15 ms de DPCs continuam existindo em 3
núcleos (1,3833 ms/núcleo, 34,6% de um período cada), o DPC de GPU de 0,7 ms
continua ocupando o barramento e o scheduler pode reencontrar contenção se os
núcleos dedicados saturarem. O glitch de áudio é resolvido por engenharia de
afinidade e chunking, não por eliminação de interrupções.
