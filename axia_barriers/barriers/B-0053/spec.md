# B-0053 — Penalidade de Memória de Segurança Baseada em Virtualização (VBS / HVCI Tax)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Penalidade de Memória de Segurança Baseada em Virtualização (VBS / HVCI Tax)

### Natureza da afirmação

Virtualization-Based Security (VBS) e Hypervisor-Protected Code Integrity (HVCI)
mantêm o sistema abaixo de um hipervisor e verificam páginas executáveis antes de
concedê-las. O custo aparece em três contadores determinísticos por segundo de
CPU: (i) transições de syscall que cruzam a fronteira da VM; (ii) caminhadas de
tabela de páginas (SLAT/EPT) quando a TLB de segundo nível falha; (iii)
concessões de página executável validadas pelo HVCI. O imposto é um custo de
engenharia mensurável e pode ser reduzido sem desligar VBS/HVCI — não é lei
física, mas também não é zero.

Modelo por segundo de CPU em ms/s:

\[
T_{\text{base}} = \frac{S\,c_s}{1000} + A\,p_f\,t_{\text{walk}}\cdot 10^{-6} + \frac{G\,c_g}{1000},
\]

\[
T_{\text{axia}} = \frac{(S/b)\,c_s}{1000} + \frac{A\,p_f}{h}\,t_{\text{walk}}\cdot 10^{-6} + \frac{(G/q)\,c_g}{1000},
\]

\[
\text{pct} = \frac{T}{10}\ (\%),\qquad
R = \frac{T_{\text{base}}}{T_{\text{axia}}},\qquad
T_{\text{frame}} = T_{\text{util}}\left(1 + \frac{T}{1000}\right).
\]

A redação dos lotes usa \(\lceil S/b \rceil\); no cenário \(S=80\,000\), \(b=4\)
são exatamente \(20\,000\) lotes. Páginas gigantes de 2 MB reduzem falhas de TLB
por \(h=8\); o pool de código candidato reduz concessões por \(q=5\). A carga
útil de quadro é \(T_{\text{util}}=15{,}0\) ms e o orçamento de 60 Hz é
\(1000/60=16{,}6667\) ms.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | syscalls por segundo (80 000) | \(\mathbb{N}_{\ge1}\) | 1/s |
| \(c_s\) | custo por syscall na fronteira VBS (1,2) | \(\mathbb{R}_{>0}\) | µs |
| \(b\) | syscalls por lote (4) | \(\mathbb{N}_{\ge1}\) | — |
| \(A\) | acessos de memória por segundo (\(2\times10^9\)) | \(\mathbb{R}_{>0}\) | 1/s |
| \(p_f\) | fração de falhas L2 TLB (0,0005) | \(0<p_f<1\) | — |
| \(t_{\text{walk}}\) | custo de caminhada SLAT/EPT (40) | \(\mathbb{R}_{>0}\) | ns |
| \(h\) | redução de falhas por páginas 2 MB (8) | \(\mathbb{N}_{\ge1}\) | — |
| \(G\) | concessões de página executável por segundo (1 500) | \(\mathbb{N}_{\ge1}\) | 1/s |
| \(c_g\) | custo de validação HVCI por concessão (12) | \(\mathbb{R}_{>0}\) | µs |
| \(q\) | redução de concessões por pool de código (5) | \(\mathbb{N}_{\ge1}\) | — |
| \(T_{\text{base}},T_{\text{axia}}\) | imposto de CPU (154 → 32,6) | \(\mathbb{R}_{>0}\) | ms/s |
| pct | imposto como % de um núcleo (15,4 → 3,26) | \(\mathbb{R}_{>0}\) | % |
| \(T_{\text{util}}\) | trabalho útil por quadro (15,0) | \(\mathbb{R}_{>0}\) | ms |
| \(T_{\text{frame}}\) | duração do quadro (17,31 → 15,489) | \(\mathbb{R}_{>0}\) | ms |
| \(R\) | redução do imposto (4,7239…) | \(\mathbb{R}_{>1}\) | — |
| \(G_f\) | ganho de quadro/FPS (1,11757…) | \(\mathbb{R}_{>1}\) | — |

### Cenário exato

- syscalls: \(80\,000\times1{,}2/1000=96\) ms/s; lotes de 4: \(20\,000\times1{,}2/1000=24\) ms/s;
- SLAT: \(2\times10^9\times0{,}0005=10^6\) caminhadas/s \(\times40\) ns \(=40\) ms/s; com \(h=8\): \(5\) ms/s;
- HVCI: \(1500\times12/1000=18\) ms/s; com \(q=5\): \(3{,}6\) ms/s;
- \(T_{\text{base}}=96+40+18=154\) ms/s \(=15{,}4\%\) de um núcleo;
- \(T_{\text{axia}}=24+5+3{,}6=32{,}6\) ms/s \(=3{,}26\%\);
- \(R=154/32{,}6=770/163=4{,}723926\ldots\times\);
- \(T_{\text{frame,base}}=15{,}0\times1{,}154=17{,}31\) ms (\(\text{FPS}=57{,}7701\)) \(>16{,}6667\) ms;
- \(T_{\text{frame,axia}}=15{,}0\times1{,}0326=15{,}489\) ms (\(\text{FPS}=64{,}5619\)) \(<16{,}6667\) ms;
- \(G_f=17{,}31/15{,}489=5770/5163=1{,}117567\ldots\times\);
- VBS/HVCI permanecem ativos: todos os três componentes de \(T_{\text{axia}}\) são positivos.

### Hipóteses

- **H1:** os três custos são aditivos em ms/s de um único núcleo e independentes.
- **H2:** agrupar 4 syscalls por transição preserva a semântica e reduz o número
  de travessias de \(S\) para \(S/4\).
- **H3:** páginas gigantes de 2 MB reduzem a taxa de falhas de SLAT em 8× sem
  remover a tradução de segundo nível.
- **H4:** um pool de código pré-validado reduz as concessões HVCI em 5×; as
  concessões restantes ainda são verificadas individualmente.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: identidade do imposto, frações 770/163, 5770/5163, 1731/100; Z3: positividade dos três componentes e orçamento 60 Hz |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 do teste Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios/fronteira com seed fixa atacando imposto nulo, VBS desligado e ganhos |
| L5 | `verify_axia.py` | `axia/testes/b0053_vbs_hvci.ax` e `src/mecanismo.ax` compilados/executados via `safe_runner` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 15,4% → 3,26% (4,7239×), quadro 17,31 → 15,489 ms, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente exigidas pelo protocolo de 7 camadas |

## Mecanismo

O teste Axia real `axia/testes/b0053_vbs_hvci.ax` conta lotes com
`agrupar(n, lote)` (laço `para i em intervalo(0, n)` e `se i % lote == 0`),
verificando `agrupar(80000, 4) == 20000`, soma os três componentes com
`soma3(a, b, c)` sobre uma `Lista[Real]` e calcula imposto base/mitigado,
percentuais, tempos de quadro, FPS, redução e ganho. Afirma que os três
componentes mitigados são positivos (VBS/HVCI ativos), que o baseline perde
16,667 ms, que o mecanismo cabe em 60 Hz, que a redução está entre 4,72 e 4,73
e imprime `BITS` com bits f64 determinísticos conferidos contra mpmath de 100
dígitos. `src/mecanismo.ax` reconstrói os laços e fixa os bits de imposto
base/Axia, redução e ganho de quadro.

### Classificação honesta

`VERIFIED_BROKEN`: o imposto de VBS/HVCI cai de 154 ms/s (15,4% de um núcleo)
para 32,6 ms/s (3,26%) — 4,7239× menor — mantendo os três mecanismos de
segurança ativos, e o quadro passa de 17,31 ms (57,77 FPS, perde 60 Hz) para
15,489 ms (64,56 FPS, 1,1176×). O imposto não é eliminado: ainda restam
32,6 ms/s de custo real de virtualização e verificação de código, e o teto é
\(T_{\text{util}}=15{,}0\) ms; desligar VBS/HVCI não faz parte do mecanismo.
