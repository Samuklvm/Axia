# B-0079 — Latência de Despacho e Troca de Contexto em Aceleradores Locais (NPU/DSP Dispatch Tax)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Latência de Despacho e Troca de Contexto em Aceleradores Locais (NPU/DSP Dispatch Tax)

### Natureza da afirmação

Cada kernel despachado a uma NPU/DSP paga latência fixa de despacho
\(d\) mais troca de contexto \(s\), independentemente do tamanho do trabalho.
Num grafo com \(N\) kernels pequenos de computo \(c\), o tempo baseline é
\(N(d+s+c)\); quando \(d+s \gg c\), a maior parte do tempo é imposto de
despacho. Fundindo os kernels em \(B=N/g\) super-kernels de \(g\) operações,
os despachos caem de \(N\) para \(B\) sem alterar o computo total \(Nc\).
A barreira é o custo fixo por despacho, não o computo do acelerador.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | kernels no grafo (96) | \(\mathbb{N}\) | kernels |
| \(g\) | operações por super-kernel (12) | \(\mathbb{N}\) | ops |
| \(B\) | número de fusões \(N/g = 8\) | \(\mathbb{N}\) | super-kernels |
| \(d\) | latência de despacho (0,00020) | \(\mathbb{R}_{>0}\) | s |
| \(s\) | troca de contexto (0,00005) | \(\mathbb{R}_{>0}\) | s |
| \(p=d+s\) | custo por despacho (0,00025) | \(\mathbb{R}_{>0}\) | s |
| \(c\) | computo por kernel (0,00015) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{base}}\) | \(N(p+c) = 0{,}0384\) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{Axia}}\) | \(Bp+Nc = 0{,}0164\) | \(\mathbb{R}_{>0}\) | s |
| \(S\) | ganho \(T_{\text{base}}/T_{\text{Axia}} = 96/41\) | \(\mathbb{R}_{>1}\) | — |
| \(\phi_{\text{base}}, \phi_{\text{Axia}}\) | frações de overhead \(5/8\) e \(5/41\) | \([0,1]\) | — |

### Equações e cenas exatas

\[
T_{\text{base}} = N(p+c),\qquad
T_{\text{Axia}} = \frac{N}{g}p + Nc,\qquad
S = \frac{p+c}{p/g+c},\qquad
\phi_{\text{base}} = \frac{p}{p+c},\qquad
\phi_{\text{Axia}} = \frac{(N/g)p}{T_{\text{Axia}}}.
\]

Cena: \(N=96\), \(g=12\), \(B=8\), \(d=0{,}20\) ms, \(s=0{,}05\) ms,
\(p=0{,}25\) ms, \(c=0{,}15\) ms. \(T_{\text{base}} = 96\times0{,}40 =
38{,}4\) ms; \(T_{\text{Axia}} = 8\times0{,}25 + 96\times0{,}15 = 2{,}0 +
14{,}4 = 16{,}4\) ms; \(S = 96/41 \approx 2{,}34146\times\); overhead de
despacho cai de 24 ms para 2 ms (12× menos) e sua fração cai de
\(0{,}625\) para \(5/41 \approx 0{,}12195\). O computo total permanece
\(0{,}0144\) s.

### Hipóteses

- **H1:** cada despacho custa \(p=d+s\) fixo, independente do número de
  operações fundidas; a fusão de \(g\) operações não altera o computo total
  \(Nc\) nem a semântica.
- **H2:** o grafo é particionável em \(B=N/g\) grupos iguais de \(g\) operações
  e não há dependências que impeçam a fusão dentro do grupo.
- **H3:** o despacho e a troca de contexto são seriais em relação ao computo
  no modelo (sem overlap assíncrono).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo de despacho, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy: \(T_{\text{Axia}}=Np/g+Nc\), \(S=96/41\), \(\phi\) exatos; Z3: \(T_{\text{Axia}}\le T_{\text{base}}\) e \(S\le g\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via; bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.300 casos aleatórios (N,g,p,c) e fronteiras g=1 e g=N |
| L5 | `verify_axia.py` | `axia/testes/b0079_dispatch_tax.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 38,4 → 16,4 ms, overhead 62,5% → 12,2% |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0079_dispatch_tax.ax` executa um laço sobre os 96 kernels: cada
iteração soma \(p+c\) ao baseline e contabiliza um novo despacho apenas quando
`k % 12 == 0` para a versão fusionada, somando tambem o computo de cada
kernel. O programa afirma os totais (38,4 ms vs 16,4 ms), que o overhead de
despacho cai 12× (24 ms vs 2 ms), que a fração de overhead cai de 0,625 para
\(\approx 0{,}122\), e imprime `BITS`, `DISPATCH` e `AXIA-OK`.
`src/mecanismo.ax` repete a contagem em laço com os mesmos invariantes.
Compilado e executado pelo compilador nativo Axia.

### Classificação honesta

`VERIFIED_BROKEN`: o imposto de despacho é um custo de engenharia real e é
quebrado por fusão de kernels (2,3415× no cenário, overhead de 62,5% para
12,2%). O computo total de 14,4 ms e a latência residual de 2,0 ms dos 8
despachos permanecem; o limite \(S\le g=12\) é respeitado.
