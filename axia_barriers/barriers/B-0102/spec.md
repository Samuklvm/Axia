# B-0102 — Penhasco de Precisão em Z-Buffer de 16 Bits em Dispositivos Móveis

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Penhasco de Precisão em Z-Buffer de 16 Bits em Dispositivos Móveis

### Natureza da afirmação

Na projeção perspectiva padrão com near \(n\) e far \(f\), a profundidade
normalizada é

\[
d(z)=\frac{f(z-n)}{(f-n)z},\qquad
\frac{dd}{dz}=\frac{fn}{(f-n)z^2}.
\]

Um z-buffer UNORM de \(b\) bits tem passo \(1/(2^b-1)\), logo a resolução
espacial em metros na distância \(z\) é

\[
\Delta z_b(z)=\frac{1}{(2^b-1)\,dd/dz}
= \frac{z^2(f-n)}{fn(2^b-1)},
\]

que cresce com \(z^2\) — o penhasco de precisão. Para 16 bits,
\(\Delta z_{16}=z^2(f-n)/(fn\cdot65535)\). O modelo de 24 bits usado no teste
aplica um fator nominal de 256× (\(\Delta z_{24}=\Delta z_{16}/256\)).
A solução Axia usa reversed-Z em float32:

\[
d_{\mathrm{rev}}(z)=1-d(z)=\frac{n(f-z)}{(f-n)z},\qquad
\left|\frac{dd_{\mathrm{rev}}}{dz}\right|=\frac{fn}{(f-n)z^2},
\]

\[
\Delta z_{\mathrm{rev}}(z)=
\frac{\operatorname{ulp}_{32}(d_{\mathrm{rev}}(z))}
{|dd_{\mathrm{rev}}/dz|},\qquad
\operatorname{ulp}_{32}(x)=2^{e-23},\; x\in[2^e,2^{e+1}).
\]

O limiar de colisão para separação \(\epsilon=0{,}001\) m é
\(z_{\max}=\sqrt{\epsilon fn(2^{16}-1)/(f-n)}\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(z\) | distância à câmera (cenas: 10, 100, 500) | \((n,f)\) | m |
| \(n\) | plano near (0,1) | \(\mathbb{R}_{>0}\) | m |
| \(f\) | plano far (1000) | \(\mathbb{R}_{>n}\) | m |
| \(b\) | bits do z-buffer UNORM (16, 24) | \(\mathbb{N}_{>0}\) | bits |
| \(d(z)\) | profundidade padrão | \((0,1)\) | — |
| \(d_{\mathrm{rev}}(z)\) | profundidade reversed-Z | \((0,1)\) | — |
| \(\epsilon\) | separação mínima desejada (0,001) | \(\mathbb{R}_{>0}\) | m |
| \(\operatorname{ulp}_{32}\) | unidade no último lugar float32 | \(\mathbb{R}_{>0}\) | — |

### Cenas exatas

1. 16 bits em \(z=10\): \(1{,}526\) cm; em \(z=100\): \(1{,}526\) m; em
   \(z=500\): \(38{,}1437\) m.
2. 24 bits (fator 256): em \(z=500\), \(0{,}148999\) m — exatamente 256× mais
   fino que 16 bits no modelo do teste.
3. Reversed-Z float32 em \(z=500\): \(d_{\mathrm{rev}}\approx1{,}0001\cdot10^{-4}
   \in[2^{-14},2^{-13})\), \(\operatorname{ulp}=2^{-37}\);
   \(|d'_{\mathrm{rev}}|=1/2.499.750\); resolução
   \(\approx1{,}8188\cdot10^{-5}\) m, ganho \(\approx2{,}097.184\times\) sobre 16
   bits.
4. Limiar de 1 mm: \(z_{\max}=\sqrt{0{,}001\cdot1000\cdot0{,}1\cdot65535/999{,}9}
   \approx2{,}5601\) m; além disso o z-buffer de 16 bits funde objetos separados
   por 1 mm.
5. Perto da câmera a precisão reversed melhora: em \(z=100\),
   \(\Delta z_{\mathrm{rev}}\approx5{,}82\,\mu m<10\,\mu m\), e em \(z=10\) é
   ainda menor.

### Hipóteses

- **H1:** projeção perspectiva padrão com \(n=0{,}1\) m e \(f=1000\) m,
  profundidade normalizada em \([0,1]\).
- **H2:** o z-buffer de 16 bits é UNORM com \(2^{16}-1=65535\) níveis; o
  modelo de 24 bits usa fator 256 para quantificar o byte extra.
- **H3:** em reversed-Z, \(d_{\mathrm{rev}}=1-d\) é armazenado em float32 e o
  erro local é um ULP dividido pela derivada \(|d'_{\mathrm{rev}}|\).
- **H4:** o custo de conversão/armazenamento float32 não altera a geometria;
  a precisão relevante é a resolução espacial local.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e limiar de 1 mm |
| L2 | `verify_symbolic.py` | SymPy/Z3: derivadas, resolução 16/24/reversed, limiar e ganhos |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: \(n,f,z\), 16/24 bits, ULP e limiar |
| L5 | `verify_axia.py` | `axia/testes/b0102_zbuf16.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 16 bits 38,14 m → reversed 1,82e-5 m em z=500; 3 runs |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0102_zbuf16.ax` implementa em Axia `pow2i`, `ulp_f32` (extrai o
expoente binário por laço), `raiz_q` (Newton com 80 iterações), `res16` e
`res_rev32`. Calcula a resolução de 16 bits em 10/100/500 m
(0,01526/1,526/38,14 m), o ganho nominal de 256× para 24 bits, a resolução
reversed-Z float32 em 500 m (1,8188e-5 m), o ganho de 2,10 milhões de vezes e o
limiar de 2,5601 m para 1 mm. `src/mecanismo.ax` percorre \(z=\{1,10,100,500,900\}\)
e verifica em laço \(d_{\mathrm{rev}}+d=1\), \(d_{\mathrm{rev}}\) estritamente
decrescente com \(z\) e os valores 1/9999 em 500 m, 1/89991 em 900 m e a soma
0,110822.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: troca o z-buffer UNORM de 16 bits — cuja resolução
cai com \(z^2\) até 38,14 m em 500 m — por reversed-Z float32, cuja resolução em
500 m é 1,82e-5 m (≈2,1 milhões de vezes mais fina), invertendo a distribuição
de precisão para perto da câmera. O limite de float32 continua explícito e
quantificado por \(\operatorname{ulp}_{32}\).
