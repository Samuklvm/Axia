# B-0050 — Overhead de Virtualização e Tradução OpenGL-Vulkan em Emuladores Android no Desktop

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Overhead de Virtualização e Tradução OpenGL-Vulkan em Emuladores Android no Desktop

### Natureza da afirmação

Emuladores Android no desktop combinam duas camadas de custo por quadro: (i)
virtualização com transições convidado↔hospedeiro (saídas de VM, doorbells de
virtio-gpu/gfxstream) e cópia/readback de framebuffer através da fronteira da VM;
(ii) tradução OpenGL ES → Vulkan (backend ANGLE ou equivalente) com validação de
estado, emissão de comandos e compilação de pipelines. O imposto é mensurável em
contadores determinísticos de chamadas, saídas de VM e bytes copiados; não é lei
física.

Modelo por quadro com \(N\) desenhos, custo \(t_{\text{draw}}\) (µs) por desenho
traduzido, \(E\) saídas de VM a \(t_{\text{exit}}\) µs cada, cópia/readback
\(c_{\text{copy}}\) ms e tempo de GPU \(T_{\text{gpu}}\):

\[
O = \frac{N\,t_{\text{draw}} + E\,t_{\text{exit}}}{1000} + c_{\text{copy}},\qquad
T = T_{\text{gpu}} + O,\qquad
\text{FPS} = \frac{1000}{T}.
\]

O mecanismo Axia agrupa saídas de VM por fator \(f=5\) (\(E'=\lceil E/f\rceil\)),
reduz a tradução por desenho com cache de pipelines/descritores
(\(t'_{\text{draw}}<t_{\text{draw}}\)) e troca o readback por superfície
compartilhada zero-copy (\(c'_{\text{copy}}<c_{\text{copy}}\)). Ganhos:
\(G=T_{\text{base}}/T_{\text{axia}}\), \(R_O=O_{\text{base}}/O_{\text{axia}}\),
\(R_{\text{copy}}=c_{\text{copy,base}}/c_{\text{copy,axia}}\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | desenhos por quadro (800) | \(\mathbb{N}_{\ge1}\) | draws/frame |
| \(t_{\text{draw}}\) | custo de tradução por desenho (2,5 → 1,4) | \(\mathbb{R}_{>0}\) | µs/draw |
| \(E\) | saídas de VM por quadro (40 → 8) | \(\mathbb{N}_{\ge1}\) | exits/frame |
| \(t_{\text{exit}}\) | custo por saída de VM (18) | \(\mathbb{R}_{>0}\) | µs/exit |
| \(c_{\text{copy}}\) | cópia/readback por quadro (1,8 → 0,1) | \(\mathbb{R}_{>0}\) | ms |
| \(T_{\text{gpu}}\) | renderização na GPU hospedeira (12,5) | \(\mathbb{R}_{>0}\) | ms |
| \(O_{\text{base}},O_{\text{axia}}\) | overhead de virtualização+tradução | \(\mathbb{R}_{>0}\) | ms |
| \(T_{\text{base}},T_{\text{axia}}\) | tempo de quadro | \(\mathbb{R}_{>0}\) | ms |
| \(G,R_O,R_{\text{copy}}\) | ganhos de quadro, overhead e cópia | \(\mathbb{R}_{>1}\) | — |

### Cenário exato

\(N=800\), \(t_{\text{draw,base}}=2{,}5\), \(E=40\), \(t_{\text{exit}}=18\),
\(c_{\text{copy,base}}=1{,}8\), \(T_{\text{gpu}}=12{,}5\); mecanismo com
\(t_{\text{draw,axia}}=1{,}4\), \(E'=8\), \(c_{\text{copy,axia}}=0{,}1\):

- \(O_{\text{base}} = (800\times2{,}5 + 40\times18)/1000 + 1{,}8 = 2{,}0+0{,}72+1{,}8 = 4{,}52\) ms;
- \(O_{\text{axia}} = (800\times1{,}4 + 8\times18)/1000 + 0{,}1 = 1{,}12+0{,}144+0{,}1 = 1{,}364\) ms;
- \(T_{\text{base}} = 12{,}5+4{,}52 = 17{,}02\) ms (\(58{,}7544\) FPS) \(> 16{,}6667\) ms (perde 60 Hz);
- \(T_{\text{axia}} = 12{,}5+1{,}364 = 13{,}864\) ms (\(72{,}1293\) FPS) \(< 16{,}6667\) ms;
- \(G = 17{,}02/13{,}864 = 4255/3466 = 1{,}227640\ldots\);
- \(R_O = 4{,}52/1{,}364 = 1130/341 = 3{,}313783\ldots\);
- \(R_{\text{copy}} = 1{,}8/0{,}1 = 18\); saídas de VM \(40/8 = 5\times\).

### Hipóteses

- **H1:** \(T_{\text{gpu}}\) é independente do custo de tradução/VM na CPU.
- **H2:** no baseline cada desenho paga tradução completa, cada saída de VM paga
  \(t_{\text{exit}}\) e o framebuffer é copiado/readback a cada quadro.
- **H3:** o agrupamento de doorbells reduz as saídas de 40 para 8 (5:1) sem
  perder comandos; o cache de pipelines reduz o custo por desenho para 1,4 µs.
- **H4:** a superfície compartilhada (AHardwareBuffer/dma-buf) reduz a cópia de
  1,8 ms para 0,1 ms, mas não elimina sincronização nem o custo da GPU.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: identidade de \(O_{\text{base}}-O_{\text{axia}}\), frações exatas 4255/3466, 1130/341; Z3: desigualdades lineares e orçamento 60 Hz |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 do teste Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios/fronteira com seed fixa atacando piso da GPU, agrupamento de exits e orçamento |
| L5 | `verify_axia.py` | `axia/testes/b0050_android_vulkan.ax` e `src/mecanismo.ax` compilados/executados via `safe_runner` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 17,02 ms (58,75 FPS) vs 13,864 ms (72,13 FPS), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente exigidas pelo protocolo de 7 camadas |

## Mecanismo

`axia/testes/b0050_android_vulkan.ax` implementa `conta_exits(base, lote)` com
laço `para i em intervalo(0, base)` e `se i % lote == 0`, contando 40 → 8 saídas
com lote 5, e `overhead_ms(draws, t_draw_us, exits, t_exit_us, copia_ms)` que
converte µs em ms e soma a cópia. O programa calcula \(O_{\text{base}}\),
\(O_{\text{axia}}\), tempos de quadro, FPS, ganho, redução de overhead e de
cópia, afirma que o baseline excede \(1000/60\) ms, que o mecanismo cabe no
orçamento, que a redução de cópia é 18× e imprime `BITS` com os padrões f64
determinísticos conferidos contra mpmath de 100 dígitos. `src/mecanismo.ax`
repete o cálculo de forma independente e fixa os bits de overhead base/Axia,
ganho de quadro e redução de overhead.

### Classificação honesta

`VERIFIED_BROKEN`: o imposto de virtualização+tradução cai de 4,52 ms para
1,364 ms por quadro (3,3138×), as saídas de VM caem 5×, a cópia/readback cai 18×
e o quadro passa de 17,02 ms (58,75 FPS, abaixo de 60 Hz) para 13,864 ms
(72,13 FPS, 1,2276×). O custo não é anulado: ainda restam 1,364 ms de overhead
traduzido e 12,5 ms de GPU; a virtualização e a camada OpenGL→Vulkan continuam
presentes.
