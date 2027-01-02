# B-0052 — Serialização na Thread Principal de UI e Motores de Jogos (Main-Thread Bottleneck)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Serialização na Thread Principal de UI e Motores de Jogos (Main-Thread Bottleneck)

### Natureza da afirmação

Motores de jogos e toolkits de UI executam na thread principal tudo que toca o
estado da janela: layout/render de UI, despacho de eventos, fence de submissão,
lógica de jogo, submissão de comandos e física. O trabalho é serializado por
construção, mesmo quando existem núcleos ociosos. O gargalo é um custo de
arquitetura de execução — a serialização pode ser quebrada para tarefas sem
dependência de UI — e não uma lei física.

Modelo com tempo serial \(T_s = t_{\text{ui}} + t_{\text{disp}} + t_{\text{fence}}\),
três tarefas de worker \((a \ge b \ge c)\) escalonadas por LPT em \(W\) threads e
duração do quadro \(T(W) = T_s + \operatorname{makespan}_W(a,b,c)\):

\[
M_1 = a+b+c,\qquad
M_2 = \max(a,\, b+c),\qquad
M_W = \max(a,b,c)\ \ (W \ge 3),
\]

\[
T(1) = t_{\text{base}},\qquad
G(W) = \frac{T(1)}{T(W)},\qquad
A = \frac{T(1)}{T_s},\qquad
E(W) = \frac{G(W)}{W},
\]

\[
A = \lim_{W\to\infty} \frac{T(1)}{T(W)} \quad\text{(limite de Amdahl com } T_s\text{ serial)}.
\]

O escalonador LPT atribui a tarefa mais longa à thread menos carregada; para
\(W=2\), atribui \(a\) e \(b\) e depois \(c\) à thread de menor carga, resultando
em \(\max(a, b+c)\). Para \(W\ge3\), cada tarefa ganha uma thread e o makespan
é o da tarefa mais longa \(a\). A quarta thread não ajuda: só há três tarefas.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(t_{\text{ui}}\) | layout/render de UI serial (3,0) | \(\mathbb{R}_{\ge0}\) | ms |
| \(t_{\text{disp}}\) | despacho de eventos serial (0,5) | \(\mathbb{R}_{\ge0}\) | ms |
| \(t_{\text{fence}}\) | fence de submissão serial (0,5) | \(\mathbb{R}_{\ge0}\) | ms |
| \(T_s\) | tempo serial total (4,0) | \(\mathbb{R}_{>0}\) | ms |
| \(a\) | tarefa mais longa: lógica (5,5) | \(\mathbb{R}_{>0}\) | ms |
| \(b\) | tarefa média: submissão (4,0) | \(\mathbb{R}_{>0}\) | ms |
| \(c\) | tarefa curta: física (3,5) | \(\mathbb{R}_{>0}\) | ms |
| \(W\) | threads de worker (\(1,2,3,4\)) | \(\mathbb{N}_{\ge1}\) | threads |
| \(M_W\) | makespan do escalonador LPT | \(\mathbb{R}_{>0}\) | ms |
| \(T(W)\) | duração do quadro | \(\mathbb{R}_{>0}\) | ms |
| \(G(W)\) | ganho de quadro/FPS | \(\mathbb{R}_{\ge1}\) | — |
| \(A\) | limite de Amdahl \(T(1)/T_s\) (4,25) | \(\mathbb{R}_{>1}\) | — |
| \(E(W)\) | eficiência paralela \(G(W)/W\) | \(\mathbb{R}_{>0}\) | — |

### Cenário exato

\(t_{\text{ui}}=3{,}0\), \(t_{\text{disp}}=0{,}5\), \(t_{\text{fence}}=0{,}5\),
\(T_s=4{,}0\) ms; \((a,b,c)=(5{,}5;4{,}0;3{,}5)\) ms:

- \(W=1\): \(M_1=13{,}0\), \(T(1)=4{,}0+13{,}0=17{,}0\) ms (58,8235 FPS) \(>16{,}6667\) ms (perde 60 Hz);
- \(W=2\): \(M_2=\max(5{,}5;\,4{,}0+3{,}5=7{,}5)=7{,}5\), \(T(2)=11{,}5\) ms (86,9565 FPS);
- \(W=3\): \(M_3=\max(5{,}5;4{,}0;3{,}5)=5{,}5\), \(T(3)=9{,}5\) ms (105,2632 FPS);
- \(W=4\): \(M_4=5{,}5\), \(T(4)=9{,}5\) ms — platô (4ª thread ociosa);
- \(G(3)=17{,}0/9{,}5=34/19=1{,}789474\ldots\times\);
- limite de Amdahl \(A=17{,}0/4{,}0=17/4=4{,}25\times\) (com \(W\to\infty\));
- eficiência \(E(3)=(34/19)/3=34/57=0{,}596491\ldots\) (59,65%);
- o platô real é \(T=9{,}5\) ms, não \(4{,}0\) ms: a granularidade das três tarefas
  limita o makespan a \(a=5{,}5\) ms; o limite de Amdahl de 4,25× é inatingível
  com apenas três tarefas e fica declarado como teto assintótico.

### Hipóteses

- **H1:** UI, despacho e fence têm dependência estrita entre si e da thread
  principal; nenhum pode ser movido para workers neste modelo.
- **H2:** lógica, submissão e física não têm dependências entre si e podem rodar
  em paralelo em workers com custo de sincronização zero.
- **H3:** o escalonador LPT ordena tarefas de forma decrescente e atribui cada
  tarefa à thread menos carregada, como implementado em `escala_lpt`.
- **H4:** mais de três workers não reduz o makespan (platô em \(W=3\)); o limite
  de Amdahl \(A=4{,}25\) é teto assintótico, não promessa de desempenho.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(M_2=\max(a,b+c)\), cenário 34/19, 17/4, 34/57; Z3: desigualdades e disjunções do LPT |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 do teste Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios/fronteira com seed fixa atacando monotonicidade, piso serial e tarefa mais longa |
| L5 | `verify_axia.py` | `axia/testes/b0052_main_thread.ax` e `src/mecanismo.ax` compilados/executados via `safe_runner` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 17,0 ms → 11,5 ms → 9,5 ms (platô), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente exigidas pelo protocolo de 7 camadas |

## Mecanismo

O teste Axia real `axia/testes/b0052_main_thread.ax` implementa `max2` e
`escala_lpt(w, a, b, c)` com casos explícitos para \(W=1\) (soma), \(W=2\)
(\(\max(a, b+c)\) via `menor`/`maior`) e \(W\ge3\) (\(\max(a,b,c)\)). Calcula
\(T_s = 3{,}0+0{,}5+0{,}5\), \(T(1)=17{,}0\), \(T(2)=11{,}5\), \(T(3)=T(4)=9{,}5\),
FPS base/mecanizado, ganho, limite de Amdahl e eficiência; roda um laço real
sobre \(W=1..4\) afirmando que \(T(W)\) é monótono não crescente e nunca desce
abaixo de \(T_s + a = 9{,}5\) ms. Afirma 17,0/11,5/9,5, platô \(T(4)=T(3)\),
ganho \(\approx1{,}7895\), Amdahl \(\approx4{,}25\), eficiência \(\approx0{,}5965\)
e imprime `BITS` com bits f64 determinísticos verificados contra mpmath de 100
dígitos. `src/mecanismo.ax` reconstrói o escalonador e fixa os bits de
\(T(1),T(2),T(3)\), ganho e limite de Amdahl.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: tirar lógica, submissão e física da thread principal
com um escalonador LPT determinístico derruba o quadro de 17,0 ms para 9,5 ms
com 3 workers (1,7895×, de 58,82 para 105,26 FPS), fazendo o quadro caber em
60 Hz com folga. A mudança é de paradigma — o motor passa a ter um grafo de
trabalho explícito com barreiras de sincronização, em vez de uma thread
principal onipotente. Os limites são honestos: o platô é 9,5 ms (a quarta
thread fica ociosa e a tarefa mais longa de 5,5 ms manda), o tempo serial de
4,0 ms não some (limite de Amdahl 4,25× é apenas teto assintótico) e a
eficiência com 3 workers é 59,65%, não 100%.
