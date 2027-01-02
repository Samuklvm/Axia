# B-0011 — Teoria do Caos e Sensibilidade às Condições Iniciais (amplificação por erro de ponto flutuante)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Teoria do Caos e Sensibilidade às Condições Iniciais (amplificação por erro de ponto flutuante)

### Natureza da afirmação

No mapa logístico com \(r=4\),

\[
x_{n+1} = f(x_n) = 4x_n(1-x_n),\qquad x_n\in[0,1],\qquad f'(x)=4-8x,
\]

o ponto \(x^*=3/4\) é fixo: \(f(3/4)=3/4\), com multiplicador \(f'(3/4)=-2\).
Uma perturbação inicial \(\delta_0=x_0-x^*\) evolui, na aproximação linear,

\[
\delta_{n+1} = -2\,\delta_n \;\Longrightarrow\; \delta_n = (-2)^n\delta_0,
\qquad |\delta_n| = 2^n|\delta_0|.
\]

O expoente de Lyapunov do mapa \(r=4\) é \(\lambda=\ln 2\): a conjugação
\(h(\theta)=\sin^2(\pi\theta)\) liga \(f\) ao mapa tenda \(\tau\) de inclinação
\(\pm2\), logo \(f(h(\theta))=h(\tau(\theta))\) e a média de \(\ln|f'|\) é
\(\ln 2\). Assim, erros de ponto flutuante de tamanho \(u\approx2^{-53}\) são
amplificados por \(2^n\) e dominam a trajetória após \(n\sim\log_2(1/u)\approx53\)
passos; em \(x_0=0{,}2\) o erro de arredondamento binary64 cresce até
\(\approx0{,}44\) no passo 60 e \(\approx0{,}19\) no passo 80.

A representação double-double \((x_h,x_l)\) mantém \(\approx106\) bits
(erro \(\approx u^2=2^{-106}\)) usando `TwoSum` (Knuth) e `TwoProd` (Dekker com
splitter \(2^{27}+1\)). Ela não elimina o expoente de Lyapunov — apenas empurra
o horizonte de previsão em \(\approx53\) passos (de \(\approx35\) para
\(\approx88\) no limiar \(10^{-6}\)), com custo de mais operações por passo.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(x_n\) | estado do mapa logístico em \(r=4\) | \([0,1]\) | — |
| \(\delta_0\) | perturbação inicial (cenário: \(2^{-50}\)) | \(\mathbb{R}_{>0}\) | — |
| \(\delta_n\) | perturbação após \(n\) passos | \(\mathbb{R}\) | — |
| \(\lambda\) | expoente de Lyapunov | \(\ln 2\) | nats/passo |
| \(u\) | erro unitário binary64 | \(2^{-53}\) | — |
| \(\varepsilon_{dd}\) | erro da representação double-double | \(\approx u^2=2^{-106}\) | — |
| \(n^*\) | horizonte até erro \(\varepsilon_{\mathrm{tol}}\) | \(\log_2(\varepsilon_{\mathrm{tol}}/\varepsilon)\) | passos |
| \(x_h,x_l\) | par high/low da trajetória Axia | \(\mathbb{F}_{64}^2\) | — |

### Hipóteses

- **H1 (mapa):** iteração determinística \(x_{n+1}=4x_n(1-x_n)\) em aritmética
  real; \(x_0\in(0,1)\).
- **H2 (amplificação):** perturbações suficientemente pequenas obedecem
  \(\delta_n=(-2)^n\delta_0\) até a saturação não linear; o erro de
  arredondamento por passo é \(O(u)\) e amplifica por \(2^n\).
- **H3 (horizonte):** com erro inicial \(\varepsilon\), o erro atinge
  \(\varepsilon_{\mathrm{tol}}\) em \(n^*\approx\log_2(\varepsilon_{\mathrm{tol}}/\varepsilon)\).
- **H4 (double-double):** `TwoSum`/`TwoProd` produzem soma e produto exatos
  do par \((x_h,x_l)\) em binary64; o erro por passo cai para \(O(u^2)\),
  mas o fator \(2^n\) por passo permanece.

### Valores exatos da cena

- Ponto fixo: \(f(3/4)=3/4\), \(f'(3/4)=-2\); \(|\delta_{30}|=2^{30}\cdot2^{-50}=2^{-20}=9{,}5367431640625\times10^{-7}\);
  valor exato não linear \(=9{,}536737053394972\times10^{-7}\) (desvio relativo
  \(\approx6{,}36\times10^{-7}\)).
- \(\lambda=\ln 2=0{,}6931471805599453\ldots\) calculado por
  \(2\operatorname{atanh}(1/3)\).
- Trajetória de \(x_0=0{,}2\) (binary64): f64 vs double-double nos passos
  20, 40, 60, 80, 90 e 100; no passo 90 o erro double-double é
  \(\approx6{,}2\times10^{-7}\) contra \(\approx0{,}107\) do f64; no passo 100
  \(\approx5{,}5\times10^{-4}\) contra \(\approx0{,}0545\) (contra a órbita
  exata de 140 dígitos).
- Ganho de horizonte: \(\Delta n=\log_2(1/u^2)-\log_2(1/u)-\log_2(1/u)=53\)
  passos; custo: representação estendida (par hi+lo) e mais operações
  por passo, com horizonte ainda finito.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, mapa, Lyapunov \(\ln2\), sensibilidade e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: ponto fixo, derivada -2, conjugação \(h\), \(\delta_n=(-2)^n\delta_0\), \(2^{30}2^{-50}=2^{-20}\), ganho de 53 passos |
| L3 | `verify_numeric.py` | mpmath 140 dps + `mpmath.iv` + dupla via: órbita exata vs f64 vs double-double (bits Axia) |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: perturbações, amplificação e double-double contra mpmath |
| L5 | `verify_axia.py` | `axia/testes/b0011_caos.ax` e `src/mecanismo.ax` reais compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: tabela de erros f64 vs double-double e bits fixos vs mpmath 140 dps |
| L7 | `verify_regression.py` | Regressão global e auditoria independente (fora deste dossiê) |

## Mecanismo

`axia/testes/b0011_caos.ax` implementa em Axia real o mapa logístico em duas
vias: f64 simples e double-double com `TwoSum`/`TwoProd`; calcula \(\ln2\) por
série de `atanh`, mede a sensibilidade \(\delta_0=2^{-50}\) em 30 passos perto
de \(3/4\) e registra passos 20..100 da trajetória de \(x_0=\text{f64}(0{,}2)\)
com bits fixos. `src/mecanismo.ax` compara f64 e double-double em 80 passos e
afirma a divergência entre as vias. O mecanismo é uma mudança de representação
(par high/low compensado) que controla a amplificação do erro de ponto
flutuante: no passo 90 o double-double ainda acerta \(\sim10^{-6}\) enquanto o
f64 já erra \(\sim0{,}1\). O custo é explícito: várias operações binary64 por
operação compensada e horizonte de previsão apenas dobrado em bits — a
sensibilidade exponencial \(2^n\) continua.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a representação double-double com compensação de
erro no núcleo do teste Axia estende o horizonte de acompanhamento da órbita
caótica em \(\approx53\) passos (erro \(\sim10^{-6}\) no passo 90 contra
\(\sim10^{-1}\) do f64), com custo declarado de representação/operações. O
expoente de Lyapunov não é violado: o horizonte continua finito e a barreira
é deslocada, não anulada.
