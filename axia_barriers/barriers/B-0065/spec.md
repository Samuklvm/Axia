# B-0065 — Degradação de Estabilidade Física sob Baixa Taxa de Sub-Steps em CPUs Lentas

## L1 — Formalização exata

**Enunciado oficial (transcrição exata do ledger):**

> Degradação de Estabilidade Física sob Baixa Taxa de Sub-Steps em CPUs Lentas

### Natureza da afirmação

Em um oscilador harmônico linear, a integração explícita com um único passo por
quadro pode ficar instável quando \(\omega h\) é grande. O teste mede o
crescimento de energia do Euler semi-implícito e mostra que o midpoint implícito
(Gauss-Legendre de 1 estágio), também com um único sub-step por quadro, preserva
a energia em aritmética exata. A afirmação de degradação é quebrada para esta
classe de sistema sem aumentar a taxa de sub-steps.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(\omega\) | frequência angular | \(\{200\}\) | rad/s |
| \(h\) | passo entre quadros | \(\{1/60\}\) | s |
| \(n\) | número de quadros | \(\{12\}\) | quadro |
| \(m\) | sub-steps do esquema de referência | \(\{8\}\) | sub-step/quadro |
| \(u\) | número de rigidez adimensional \(\omega h\) | \(\mathbb{R}_{>0}\) | — |
| \(x,v\) | posição e velocidade | \(\mathbb{R}^2\) | m, m/s |
| \(E(x,v)\) | energia mecânica | \(\frac12 v^2+\frac12\omega^2x^2\) | J |
| \(\lambda,\rho\) | autovalores e raio espectral | \(\mathbb{C},\mathbb{R}_{\ge0}\) | — |

### Equações

Para \(A=\begin{pmatrix}0&1\\-\omega^2&0\end{pmatrix}\), o Euler semi-implícito
tem matriz de passo

\[
M_{\mathrm{SE}}=\begin{pmatrix}1-h^2\omega^2 & h\\ -h\omega^2 & 1\end{pmatrix},
\qquad
\det M_{\mathrm{SE}}=1,\qquad
\operatorname{tr}M_{\mathrm{SE}}=2-u^2.
\]

A equação característica é \(\lambda^2-(2-u^2)\lambda+1=0\), com
\(u=\omega h\). Para \(u>2\), \(|{\operatorname{tr}}|>2\) e
\[
\rho=\frac{|2-u^2|+\sqrt{(2-u^2)^2-4}}{2},
\qquad u=\frac{10}{3}\Rightarrow
\operatorname{tr}=-\frac{82}{9},\quad
\lambda\in\{-9,-1/9\},\quad \rho=9>1.
\]

O midpoint implícito é
\[
M_{\mathrm{mid}}=(I-\tfrac h2 A)^{-1}(I+\tfrac h2 A),
\quad \det M_{\mathrm{mid}}=1,
\quad M_{\mathrm{mid}}^{T} G M_{\mathrm{mid}}=G,
\quad
G=\begin{pmatrix}\omega^2&0\\0&1\end{pmatrix},
\]
portanto preserva \(E(x,v)=\tfrac12 v^2+\tfrac12\omega^2x^2\) exatamente em
aritmética exata.

### Hipóteses

- **H1:** o sistema é o oscilador harmônico linear com \(\omega=200\) rad/s e
  \(h=1/60\) s, logo \(u=10/3>2\).
- **H2:** o baseline executa Euler semi-implícito com 1 sub-step por quadro.
- **H3:** a referência de 8 sub-steps usa o mesmo Euler semi-implícito com
  \(h/8\), e o midpoint implícito usa 1 sub-step por quadro.
- **H4:** a energia inicial é \(E_0=20000\) J e a comparação numérica usa `f64`.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Modelo dinâmico, matrizes, autovalores e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3 provam traço, determinante, \(\rho=9\) e invariância de energia do midpoint |
| L3 | `verify_numeric.py` | mpmath 100 dps, `mp.iv`, dupla via iteração vs \(M^{12}\) e bits f64 |
| L4 | `verify_adversarial.py` | 1.200 casos racionais: estabilidade sse \(u\le2\), preservação exata de energia |
| L5 | `verify_axia.py` | `axia/testes/b0065_physics.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico com 3 execuções e bits contra mpmath 100 dps |
| L7 | `verify_regression.py` | Regressão global e conferência do ledger |

## Mecanismo

O teste `axia/testes/b0065_physics.ax` simula 12 quadros com \(\omega=200\),
\(h=1/60\) e compara Euler semi-implícito de 1 sub-step, Euler com 8 sub-steps e
midpoint implícito de 1 sub-step. Fixa os bits das oito grandezas e confirma a
estabilidade do midpoint (`FISICA 12 8 verdadeiro`). Saída fixa:

```
BITS 4614688418178968235 4621256167635550208 4671226772094713856 5016164340838731356 4608359606790234181 4605629575894475889 4671226772094713854 4380373935806235437
FISICA 12 8 verdadeiro
AXIA-OK
```

Valores principais: \(u=10/3\), \(\rho=9\),
\(E_0=20000\), energia do Euler lento
\(E_{\mathrm{lento}}\approx2{,}243431211537031\times10^{27}\) J, razões
máxima/mínima com 8 sub-steps \(\approx1{,}2613884\) e \(\approx0{,}827599\),
energia final do midpoint \(=19999{,}999999999993\) J e pior erro relativo
`7.275957614183426e-16` (limitado por \(10^{-12}\)). O mecanismo
`src/mecanismo.ax` reexecuta a comparação de traço/autovalor e termina com
`MECANISMO 5016164340838731356 4671226772094713854 4671226772094713856` e
`B0065-MECANISMO-OK`.

### Classificação honesta

`VERIFIED_BROKEN`: a degradação de estabilidade sob baixa taxa de sub-steps é
quebrada para este oscilador ao substituir Euler semi-implícito por midpoint
implícito de 1 estágio, que preserva a energia sem aumentar o número de
sub-steps. A prova não afirma que qualquer sistema não linear seja preservado
exatamente; a classe coberta é o oscilador harmônico linear.