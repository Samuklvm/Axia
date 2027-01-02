# B-0110 — Instabilidade de Precisão mediump (FP16) em Shaders Móveis

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Instabilidade de Precisão mediump (FP16) em Shaders Móveis

### Natureza da afirmação

O tipo `mediump` de GPUs móveis é o binário IEEE 754 de meia precisão
(binary16): 1 bit de sinal, 5 bits de expoente (viés 15) e 10 bits de
mantissa. Para um número normal \(x\) com expoente
\(e=\lfloor\log_2|x|\rfloor\), o passo entre representáveis é

\[
s(x) = 2^{e-10}, \qquad
u = \frac{s(1)}{2} = 2^{-11} = 0{,}00048828125,
\]

e o erro absoluto máximo de arredondamento é \(u\,|x|\). O maior finito é
\((2-2^{-10})\,2^{15} = 65\,504\); qualquer resultado acima disso vira
\(+\infty\).

Em coordenadas de mundo grandes, o passo cresce proporcionalmente a \(|x|\):
em \(4096=2^{12}\) m, \(s=4\) m; em \(10\,000\) m (\(e=13\)), \(s=8\) m. Um
detalhe de \(0{,}25\) m some (colapsa para a mesma amostra) sempre que
\(0{,}25 < s/2\). O mecanismo é renderizar em espaço relativo à câmera:
subtrair a posição da câmera antes da quantização, de modo que os vértices
vizinhos caiam em coordenadas locais pequenas (\(0\ldots0{,}25\) m), onde
\(s(0{,}25)=2^{-12}=1/4096=0{,}000244140625\) m — \(16\,384\times\) menor que
em \(4096\) m — e o detalhe é representado exatamente (\(1024\) passos).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(x\) | coordenada avaliada em FP16 | \(\mathbb{R}_{>0}\) | m |
| \(e\) | expoente \(\lfloor\log_2 x\rfloor\) | \(\mathbb{Z}\) | — |
| \(s(x)\) | passo (ulp) \(=2^{e-10}\) | \(\mathbb{R}_{>0}\) | m |
| \(u\) | erro unitário \(=2^{-11}\) | \(\mathbb{R}_{>0}\) | — |
| \(M_{\max}\) | maior finito \(=65\,504\) | \(\mathbb{R}_{>0}\) | — |
| \(\delta\) | tamanho do detalhe (cenário: 0,25) | \(\mathbb{R}_{>0}\) | m |
| \(R\) | razão de passos mundo/local | \(\mathbb{R}_{>0}\) | — |

### Cenas exatas

1. **Binário16:** \(s(1)=1/1024=0{,}0009765625\);
   \(u=1/2048=0{,}00048828125\); \(M_{\max}=65\,504\).
2. **Mundo em \(4096\) m:** \(s=4\) m; \(4096{,}25\) quantiza em \(4096\) —
   colapso do detalhe de \(0{,}25\) m. Erro absoluto máximo
   \(u\cdot4096=2\) m.
3. **Mundo em \(10\,000\) m:** \(s=8\) m; \(10\,001\) quantiza em \(10\,000\) —
   colapso. Razão de passos contra o local \(=8/2^{-12}=32\,768\).
4. **Camera-relative:** local \(0\ldots0{,}25\) m; \(s(0{,}25)=2^{-12}=
   0{,}000244140625\) m; \(0{,}25/2^{-12}=1024\) passos exatos, sem colapso;
   erro máximo \(u\cdot0{,}25=1/8192=0{,}0001220703125\) m; razão de passos
   \(4/2^{-12}=16\,384\times\) (e de erro \(2/0{,}0001220703125=16\,384\)).
5. **Overflow:** \(256^2=65\,536>65\,504\) (infinito). O maior valor
   representável cujo quadrado ainda é finito é \(255{,}875\), com
   \(255{,}875^2=65\,472{,}015625\); \(255{,}9375\) não é representável e
   \(255{,}9375^2=65\,504{,}0039\) já excede \(M_{\max}\).
6. **Varredura de bases:** \(1024, 2048, 4096, 8192, 10\,000, 16\,384\) m:
   colapso em 6 de 6 no mundo, 0 de 6 em camera-relative.

### Hipóteses

- **H1 (binary16 estrito):** `mediump` tem 10 bits de mantissa, sem FTZ que
  altere os valores normais; a quantização é round-to-nearest.
- **H2 (detalhe sub-ulp):** \(\delta=0{,}25\) m colapsa se
  \(\delta<s/2\), i.e. \(s>0{,}5\) m (expoente \(e\ge10\)).
- **H3 (câmera conhecida em precisão maior):** a subtração
  \(p - c\) é feita em `highp`/f32 antes de o resultado local virar FP16, sem
  perda na diferença.
- **H4 (overflow exato):** \(x^2>65\,504\) produz \(+\infty\), sem saturação.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(s=2^{e-10}\), \(u=2^{-11}\), \(M_{\max}=65\,504\), colapso de \(0{,}25\) em 4096/10000/1024, razões \(16384/32768\), erros \(2\) e \(1/8192\), fronteira \(255{,}875\)/\(255{,}9375\)/\(256\); Z3: desigualdades e inteiros |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 valores binary16 representáveis, ulp \(2^{e-10}\), colapsos por expoente, camera-relative e overflow |
| L5 | `verify_axia.py` | `axia/testes/b0110_fp16_mediump.ax` e `src/mecanismo.ax` reais; controle negativo |
| L6 | `benchmark_axia.py` | Tipo A: mundo 4096 m/10.000 m colapsa 6/6; camera-relative 0/6 e razão 16.384x em 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, barreiras anteriores |

## Mecanismo

`axia/testes/b0110_fp16_mediump.ax` implementa `passo_fp16(x)` (passo
\(2^{e-10}\) por duplicação/halving a partir de \(2^{-10}\)) e
`quantiza(x, passo)` (arredondamento ao múltiplo mais próximo via
`inteiro(x/passo + 0.5)`). Confirma \(s(1)=2^{-10}\), \(u=2^{-11}\),
overflow \(256^2=65\,536>65\,504\), quadrado máximo finito
\(255{,}875^2=65\,472{,}015625\), passos \(4\) m em \(4096\) e \(8\) m em
\(10\,000\), o colapso de \(4096{,}25\to4096\) e \(10\,001\to10\,000\), a
preservação exata de \(0\) e \(0{,}25\) em camera-relative com passo
\(2^{-12}\), as razões \(16\,384\) e \(32\,768\) e os erros máximos \(2\) m
contra \(1/8192\) m. Varre 6 bases, contando 6 colapsos mundiais e 0 locais,
e fixa os bits f64 de 12 grandezas. `src/mecanismo.ax` repete a varredura com
a mesma função de quantização e comprova a fronteira de overflow e os
contadores.

### Classificação honesta

`VERIFIED_BROKEN`: a instabilidade de `mediump` em coordenadas grandes é
quebrada de frente com renderização relativa à câmera — o passo em \(4096\) m
cai de \(4\) m para \(0{,}000244140625\) m (\(16\,384\times\)), os 6 detalhes
de \(0{,}25\) m que colapsavam passam a ser exatos e o erro máximo cai de
\(2\) m para \(0{,}000122\) m. O custo honesto é manter a câmera em precisão
maior e converter para FP16 só depois da subtração; o limite físico de
\(65\,504\) e o overflow de \(256^2\) permanecem válidos e são respeitados.
