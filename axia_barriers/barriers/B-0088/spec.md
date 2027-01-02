# B-0088 — Imposto de Fill-Rate em Desfoque e Transparência de Janelas (Backdrop Filter Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Imposto de Fill-Rate em Desfoque e Transparência de Janelas (Backdrop Filter Wall)

### Natureza da afirmação

Compor uma janela translúcida com `backdrop-filter: blur(r)` obriga o compositor a
executar um kernel de desfoque por pixel de saída a cada quadro. Num blur gaussiano
separável de raio \(r\), cada passada usa \(k_1 = 2r+1\) amostras e o total é

\[
k(r) = 2(2r+1) = 4r+2 \ \text{taps/pixel}, \qquad
N = W\,H, \qquad
t(r) = \frac{N\,k(r)}{F} \ \text{s},
\]

onde \(F\) é a taxa de preenchimento (amostras/s). A parede de fill-rate é real:
para \(r=24\) numa janela 1080p, \(t=25{,}4016\) ms supera o orçamento de
\(1000/60 \approx 16{,}6667\) ms a 60 fps. O teto de taps é
\(k_{\max}=F/(60WH)\approx 64{,}3004\), o que admite no máximo \(r=15\)
(62 taps, 16,0704 ms); \(r=16\) (66 taps, 17,1072 ms) já viola o quadro.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(W,H\) | dimensões da janela (1920, 1080) | \(\mathbb{N}_{>0}\) | px |
| \(N=WH\) | pixels da janela (2.073.600) | \(\mathbb{N}_{>0}\) | px |
| \(F\) | taxa de preenchimento do compositor (\(8\times10^9\)) | \(\mathbb{R}_{>0}\) | taps/s |
| \(r\) | raio do blur (24 no cenário) | \(\mathbb{N}_{\ge0}\) | px |
| \(k(r)=4r+2\) | taps separáveis por pixel | \(\mathbb{N}_{\ge2}\) | taps/px |
| \(t(r)=Nk(r)/F\) | tempo de GPU por quadro | \(\mathbb{R}_{>0}\) | s |
| \(K\) | intervalo de reuso do backdrop estático (30) | \(\mathbb{N}_{\ge1}\) | quadros |
| \(k_{\text{amort}}=1+k/K\) | taps amortizados por quadro | \(\mathbb{R}_{>0}\) | taps/px |
| \(k_{\max}=F/(60N)\) | teto de taps para 60 fps (64,3004) | \(\mathbb{R}_{>0}\) | taps/px |

### Hipóteses

- **H1:** o blur é separável em duas passadas de \(2r+1\) amostras, sem
  aproveitamento de tiles entre pixels; \(N\) pixels são preenchidos por quadro.
- **H2:** o compositor sustenta \(F=8\times10^9\) taps/s e o orçamento de quadro é
  \(1000/60\) ms; a transparência sem blur custa 1 tap/pixel.
- **H3:** o backdrop é estático por \(K=30\) quadros consecutivos; ao final do
  ciclo há 1 refresh de \(k(r)\) taps mais 30 composições de 1 tap, total
  \(30+98=128\) taps/pixel no ciclo.
- **H4:** o custo de cache é contabilizado integralmente (refresh incluído); não
  há banda infinita nem GPU gratuita.

### Cenas exatas

1. **Sem blur (baseline transparente):** \(t_1=N/F=0{,}2592\) ms.
2. **Blur \(r=24\) sem cache:** \(k=98\), \(t=25{,}4016\) ms, 39,3676 fps — viola 60 fps.
3. **Fronteira 60 fps:** \(r=15\Rightarrow 62\) taps, 16,0704 ms (cabe);
   \(r=16\Rightarrow 66\) taps, 17,1072 ms (não cabe).
4. **Mecanismo com cache \(K=30\):** \(k_{\text{amort}}=1+98/30=128/30\),
   \(t_{\text{amort}}=1{,}10592\) ms; ganho \(25{,}4016/1{,}10592=22{,}96875\times\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: linearidade de \(t(r)\), fronteira \(r=15/16\), amortização \(128/30\) e ganho \(735/32\); Z3: \(\lfloor r\rfloor\le 15\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.500 cenários aleatórios e fronteiras de raio/orçamento |
| L5 | `verify_axia.py` | `axia/testes/b0088_backdrop_filter.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A: baseline 25,4016 ms vs cache 1,10592 ms (22,96875×), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia `axia/testes/b0088_backdrop_filter.ax` calcula o custo separável
real \(k(r)=2(2r+1)\), varre \(r=0\ldots32\) verificando a fronteira exata de 60 fps
(\(r\le15\) cabe, \(r\ge16\) estoura), modela o cache do backdrop estático por
\(K=30\) quadros com \(k_{\text{amort}}=1+k/K\) e fixa os bits f64 de todos os
tempos, fps e ganhos. `src/mecanismo.ax` simula o ciclo de 30 quadros em
contadores inteiros de operações: 30 composições de 1 tap + 1 refresh de 98 taps
= 128 taps/pixel contra 2.940 taps/pixel do baseline, confirmando o ganho exato
22,96875×. O cache não elimina o custo do blur: troca fill-rate por reuso
temporal do backdrop, reduzindo o imposto de 25,4 ms para 1,106 ms por quadro.

### Classificação honesta

`VERIFIED_BROKEN`: para backdrop estático, o imposto de fill-rate que estoura
60 fps é quebrado de frente pelo cache temporal (22,96875× medidos em contadores
exatos), mantendo explícito o custo de refresh e o teto físico
\(t=Nk/F\) para conteúdo que muda a cada quadro.
