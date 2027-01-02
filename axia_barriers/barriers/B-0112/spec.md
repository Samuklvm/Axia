# B-0112 — Falha de Adormecimento de Ilhas Físicas em Colisões Contínuas (Physics Island Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Falha de Adormecimento de Ilhas Físicas em Colisões Contínuas (Physics Island Wall)

### Natureza da afirmação

Em um solver de física com ilhas de corpos conectados por contatos, uma ilha
pode dormir após \(T_s\) ticks consecutivos sem contato ativo. Sob colisões
contínuas em algumas ilhas, um gerenciador de sono com halo de despertar global
(reset de timer por proximidade de AABB ativa) impede todas as ilhas de dormir.
Com \(I\) ilhas de \(b\) corpos, \(A\) ilhas ativas em colisão contínua, \(K\)
ticks simulados e \(T_s\) ticks de histerese:

\[
W_{\mathrm{base}} = I\,b\,K,\qquad
W_{\mathrm{mec}} = A\,b\,K + (I-A)\,b\,\min(K,T_s),
\]
\[
\text{ganho} = \frac{W_{\mathrm{base}}}{W_{\mathrm{mec}}},\qquad
\text{ganho}_{\infty} = \frac{I}{A},\qquad
B_{\mathrm{dormem}} = (I-A)\,b.
\]

A falha é um artefato de representação: o estado de sono precisa ser
propagado apenas pelo grafo de contatos ativos, não por um halo global.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(I\) | número de ilhas (64) | \(\mathbb{Z}_{\ge1}\) | ilha |
| \(b\) | corpos por ilha (16) | \(\mathbb{Z}_{\ge1}\) | corpo/ilha |
| \(A\) | ilhas com colisão contínua (4) | \(\mathbb{Z}_{1..I}\) | ilha |
| \(T_s\) | ticks consecutivos para dormir (30) | \(\mathbb{Z}_{\ge1}\) | tick |
| \(K\) | horizonte simulado (600) | \(\mathbb{Z}_{\ge1}\) | tick |
| \(W_{\mathrm{base}}\) | body-ticks de solver no baseline (614400) | \(\mathbb{Z}_{>0}\) | corpo·tick |
| \(W_{\mathrm{mec}}\) | body-ticks no mecanismo (67200) | \(\mathbb{Z}_{>0}\) | corpo·tick |
| \(B_{\mathrm{dormem}}\) | corpos dormindo ao final (960) | \(\mathbb{Z}_{\ge0}\) | corpo |

### Hipóteses

- **H1:** ilhas ativas têm ao menos um contato ativo por tick e nunca dormem.
- **H2:** no baseline, o halo de wake reseta o timer de todas as ilhas a cada
  tick enquanto houver qualquer ilha ativa.
- **H3:** no mecanismo, o timer de uma ilha inativa cresce 1 por tick e ela
  dorme ao atingir \(T_s\); contatos ativos só existem nas \(A\) ilhas ativas.
- **H4:** corpo em ilha dormindo custa 0 body-ticks de solver.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, unidades, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: 614400, 67200, ganho 64/7, regime 16, 960 dormindo |
| L3 | `verify_numeric.py` | mpmath 100 dps + intervalo + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios e simulação direta tick a tick |
| L5 | `verify_axia.py` | `axia/testes/b0112_island_sleep.ax` + `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 614400→67200 (9,142857×; 16× regime) |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0112_island_sleep.ax` simula de fato 64 ilhas × 600 ticks com
laços aninhados e estado por ilha (`timer`, `dormindo`). No baseline o halo
reseta o timer de todas as ilhas: resultado exato 614400 body-ticks, zero
corpos dormindo. No mecanismo, apenas as 4 ilhas ativas resetam o timer; as 60
ilhas isoladas contam até \(T_s=30\) e dormem: \(4\cdot16\cdot600 +
60\cdot16\cdot30 = 38400+28800 = 67200\) body-ticks, 60 ilhas/960 corpos
dormindo, ganho \(64/7\approx9{,}142857\) e 16× em regime permanente.
`src/mecanismo.ax` repete a simulação em escala reduzida (8 ilhas × 4 corpos,
1 ativa, \(T_s=5\), 60 ticks): 1920 → 380 body-ticks e 7 ilhas dormindo.
Ambos passam por `afirmar` e imprimem bits f64 fixos.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a mudança de representação — estado de sono por
ilha com histerese e propagação event-driven pelo grafo de contatos, no lugar
do halo global de wake — permite que 60 ilhas durmam durante colisões contínuas
nas outras 4, reduzindo 9,14× os body-ticks (16× em regime). Piso honesto:
ilhas no grafo de contato ativo precisam permanecer acordadas.
