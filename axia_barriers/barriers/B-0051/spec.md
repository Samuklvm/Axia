# B-0051 — Bloat Multi-Processo de Aplicativos Electron / Chromium / WebView

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Bloat Multi-Processo de Aplicativos Electron / Chromium / WebView

### Natureza da afirmação

Aplicativos Electron/Chromium/WebView executam um navegador, vários renderers,
processo de GPU, serviço de rede e utilitários — cada processo carrega sua própria
cópia do runtime (V8, bibliotecas de UI, heap), e a comunicação entre renderers e
navegador passa por IPC com serialização e cópia. O bloat é um custo real de
arquitetura de processos, não uma lei física: a duplicação de runtimes pode ser
substituída por uma arena compartilhada com um único processo, ao preço do
isolamento entre sites/views.

Modelo de memória residente com \(r\) renderers, custo fixo do processo
navegador \(B_0\), custo de GPU \(G\), rede \(N\), \(u\) utilitários a \(m_u\)
e cada renderer a \(m_r\):

\[
M_{\text{multi}} = B_0 + G + N + u\,m_u + r\,m_r, \qquad
M_{\text{axia}} = B_{\text{shared}} + A_0 + r\,a_r,
\]

\[
\eta = \frac{M_{\text{multi}}}{M_{\text{axia}}}, \qquad
\eta_{\text{marg}} = \frac{m_r}{a_r}, \qquad
C_{\text{IPC}} = K\,s\,c \quad (\text{KB/quadro}), \qquad
\dot C_{\text{IPC}} = \frac{C_{\text{IPC}}\,f}{1000}\ \text{MB/s}.
\]

No cenário \(r=4\), \(B_0=110\), \(G=140\), \(N=65\), \(u=3\), \(m_u=25\),
\(m_r=150\) MB; no mecanismo \(B_{\text{shared}}=95\), \(A_0=45\),
\(a_r=45\) MB, um único processo e handoff por referência na arena (\(c=0\)):
\(K=160\) mensagens/quadro, \(s=1{,}5\) KB, \(c=2\) cópias baseline, \(f=60\) Hz.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(r\) | renderers/views ativos (4) | \(\mathbb{N}_{\ge1}\) | — |
| \(B_0\) | RSS do processo navegador (110) | \(\mathbb{R}_{>0}\) | MB |
| \(G,N\) | RSS de GPU (140) e rede (65) | \(\mathbb{R}_{>0}\) | MB |
| \(u,m_u\) | utilitários (3) e RSS cada (25) | \(\mathbb{N}\times\mathbb{R}_{>0}\) | MB |
| \(m_r\) | RSS por renderer multi-processo (150) | \(\mathbb{R}_{>0}\) | MB |
| \(B_{\text{shared}},A_0\) | base (95) e arena compartilhada (45) | \(\mathbb{R}_{>0}\) | MB |
| \(a_r\) | contexto por view na arena (45) | \(\mathbb{R}_{>0}\) | MB |
| \(p_{\text{multi}}\) | processos baseline: \(3+u+r\) (10) | \(\mathbb{N}_{\ge1}\) | proc |
| \(p_{\text{axia}}\) | processos mecanizados (1) | \(\mathbb{N}_{\ge1}\) | proc |
| \(K,s,c\) | mensagens/quadro (160), KB cada (1,5), cópias (2) | — | KB/quadro |
| \(C_{\text{IPC}}\) | tráfego de cópia IPC por quadro (480) | \(\mathbb{R}_{\ge0}\) | KB/quadro |
| \(\dot C_{\text{IPC}}\) | taxa de cópia a 60 Hz (28,8) | \(\mathbb{R}_{\ge0}\) | MB/s |
| \(\eta,\eta_{\text{marg}}\) | razão de memória total / marginal | \(\mathbb{R}_{>1}\) | — |

### Cenário exato

- \(M_{\text{multi}} = 110 + 140 + 65 + 3\times25 + 4\times150 = 315 + 75 + 600 = 990\) MB;
- \(M_{\text{axia}} = 95 + 45 + 4\times45 = 140 + 180 = 320\) MB;
- \(\eta = 990/320 = 99/32 = 3{,}09375\times\);
- \(\eta_{\text{marg}} = 150/45 = 10/3 = 3{,}3333\ldots\times\);
- processos: \(p_{\text{multi}} = 3+3+4 = 10 \to p_{\text{axia}} = 1\) (10× menos);
- \(C_{\text{IPC}} = 160\times1{,}5\times2 = 480\) KB/quadro;
- \(\dot C_{\text{IPC}} = 480\times60/1000 = 28{,}8\) MB/s;
- na arena compartilhada o handoff é por referência: 0 cópias de payload.

### Hipóteses

- **H1:** cada renderer multi-processo duplica 150 MB de runtime/heap; o navegador
  base custa 110 MB e GPU/rede/utilitários são independentes de \(r\).
- **H2:** a arena compartilhada paga 95 MB de base e 45 MB fixos de arena, e cada
  view adicional custa 45 MB de contexto (sem duplicar o runtime).
- **H3:** o baseline troca 160 mensagens de 1,5 KB por quadro com 2 cópias cada
  (serialização + entrega); a arena compartilhada elimina essas cópias.
- **H4:** a troca é consciente: um único processo perde isolamento de endereço
  entre views; o ganho de memória não é gratuito em segurança.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: identidade \(M_{\text{multi}}-M_{\text{axia}}\), frações 99/32, 10/3, 480 KB, 28,8 MB/s; Z3: desigualdades lineares para \(r\ge1\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 do teste Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios/fronteira com seed fixa atacando contagem de processos, memória marginal e IPC |
| L5 | `verify_axia.py` | `axia/testes/b0051_electron_bloat.ax` e `src/mecanismo.ax` compilados/executados via `safe_runner` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 990 MB/10 proc/480 KB por quadro vs 320 MB/1 proc/0 cópias, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente exigidas pelo protocolo de 7 camadas |

## Mecanismo

O teste Axia real `axia/testes/b0051_electron_bloat.ax` constrói a memória
multi-processo com `rss_multi(r)` (laços que somam 3 utilitários de 25 MB e \(r\)
renderers de 150 MB sobre 110+140+65 MB) e a memória Axia com `rss_axia(r)`
(95+45 MB + \(r\times45\) MB), além de `processos_multi(r)` contando 3 + 3 + \(r\)
processos. `ipc_kb_quadro(160, 1.5, 2)` soma em laço real 160 mensagens de
1,5 KB × 2 cópias = 480 KB/quadro, convertidas em 28,8 MB/s a 60 Hz. O programa
afirma 990 MB, 320 MB, razão 3,09375×, 10 processos → 1, razão marginal 10/3 e
IPC de 480 KB, e imprime `BITS` com bits f64 determinísticos conferidos contra
mpmath de 100 dígitos. `src/mecanismo.ax` reconstrói as somas em laços e fixa os
bits de RSS multi/Axia, razão de memória e IPC por quadro.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: eliminar o multi-processo e adotar uma arena única
compartilhada com handoff por referência reduz a memória de 990 MB para 320 MB
(3,09375×; custo marginal por view 150 → 45 MB, 3,333×), os processos de 10
para 1 e as cópias de IPC de 480 KB/quadro (28,8 MB/s a 60 Hz) para zero. A
mudança é de paradigma, não um ajuste: troca o modelo de isolamento por
compartilhamento. O custo é real — um único processo não isola views entre si
(um renderer comprometido alcança a arena comum) e ainda restam 320 MB e 45 MB
por view. O isolamento não some por mágica; é deliberadamente negociado.
