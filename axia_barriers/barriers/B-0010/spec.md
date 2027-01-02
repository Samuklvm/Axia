# B-0010 — Aritmética de Ponto Flutuante (Padrão IEEE 754)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Aritmética de Ponto Flutuante (Padrão IEEE 754)

### Natureza da afirmação

O padrão IEEE 754 define o formato binary64: sinal \(s\in\{0,1\}\), expoente
\(e\in[0,2047]\) e fração \(f\in[0,2^{52}-1]\). Para normais (\(1\le e\le2046\)),

\[
x = (-1)^s\,2^{e-1023}\left(1+\frac{f}{2^{52}}\right),\qquad
\text{ulp}(x)=2^{e-1023-52}.
\]

O arredondamento padrão é para o mais próximo, com empate para o significando
par (*round-to-nearest, ties-to-even*). Em \(x\in[1,2)\), \(\text{ulp}=2^{-52}\)
e o erro unitário de arredondamento é \(u=2^{-53}\):

\[
\varepsilon_{\text{mach}}=2^{-52},\qquad u=\frac{\varepsilon_{\text{mach}}}{2}=2^{-53},
\qquad |\mathrm{fl}(a+b)-(a+b)|\le u\,|a+b|.
\]

A soma sequencial de \(n\) valores binary64 acumula erro limitado por Higham:

\[
\left|\mathrm{fl}\Big(\sum_{i=1}^n x_i\Big)-\sum_{i=1}^n x_i\right|
\le \gamma_{n-1}\sum_{i=1}^n |x_i|,\qquad
\gamma_k=\frac{k u}{1-k u},\quad k u<1.
\]

A barreira é real: em \(x=2^{53}\) o espaçamento é 2, então \(2^{53}+1\) é empate
exato e arredonda para baixo (par); oito adições de \(1\) a \(2^{53}\) são todas
absorvidas e a soma sequencial de \([2^{53},1^8,-2^{53}]\) devolve \(0\), embora
a soma exata seja \(8\). O mecanismo Axia altera a representação da acumulação:
o núcleo oferece `soma_f64` / `partes_soma_f64`, um acumulador exato em base
\(B=2^{30}\) com sinal e 71 dígitos (72 inteiros, 600 bytes), que soma os
valores binary64 sem arredondamento intermediário e arredonda uma única vez,
com empate para o par.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(x_i\) | parcelas binary64 finitas | \(\mathbb{F}_{64}\) finito | — |
| \(n\) | número de parcelas | \(\mathbb{N}_{\ge1}\) | — |
| \(u\) | erro unitário de arredondamento | \(2^{-53}\) | — |
| \(\varepsilon_{\text{mach}}\) | distância de 1 ao próximo f64 | \(2^{-52}\) | — |
| \(\gamma_k\) | fator de erro de Higham | \(\mathbb{R}_{>0}\) | — |
| \(S_{\text{IEEE}}\) | soma sequencial arredondada a cada passo | \(\mathbb{F}_{64}\) | — |
| \(S_{\text{exata}}\) | soma exata dos valores armazenados | \(\mathbb{R}\) | — |
| \(B=2^{30}\) | base do acumulador de partes | inteiro | — |
| \(d_j\) | dígitos do acumulador (71 dígitos) | \(0\le d_j<B\) | — |
| \(s\in\{-1,0,1\}\) | sinal do acumulador | inteiro | — |

### Hipóteses

- **H1 (formato):** as entradas são binary64 finitas, já arredondadas na
  criação; o mecanismo não recupera erro cometido antes da soma.
- **H2 (arredondamento):** operações IEEE 754 usam para o mais próximo com
  empate para o significando par, sem overflow/underflow no cenário.
- **H3 (cota de Higham):** para \(n u<1\) e sem overflow, o erro da soma
  sequencial satisfaz a cota \(\gamma_{n-1}\sum|x_i|\).
- **H4 (acumulador exato):** cada termo binary64 é decomposto em unidades de
  \(2^{-1074}\); a soma exata cabe em 71 dígitos base \(2^{30}\) (2130 bits,
  contra cota máxima de 2125 bits para até \(2^{27}\) termos) e o resultado é
  arredondado uma vez para binary64.

### Valores exatos da cena

- \(\text{ulp}(1)=2^{-52}\), \(u=2^{-53}\), \(\varepsilon=2u\).
- Empates: \(2^{53}+1\to2^{53}\) e \(2^{53}+3\to2^{53}+4\).
- Lista \([2^{53},1,1,1,1,1,1,1,1,-2^{53}]\) (10 termos):
  \(S_{\text{IEEE}}=0\), \(S_{\text{exata}}=8\), erro \(=8\).
- Cota de Higham: \(\gamma_9=9u/(1-9u)\), \(\sum|x_i|=2^{54}+8\),
  cota \(\gamma_9(2^{54}+8)\approx18{,}000000000000025\), razão cota/erro
  \(\approx2{,}250000000000003\).
- Subnormal mínimo preservado: \([M,M,m,-M,-M]\) com \(M=2^{1024}-2^{971}\),
  \(m=2^{-1074}\) devolve \(m\) exato.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formato binary64, cotas, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(u=2^{-53}\), empates pares, soma exata 8, cota de Higham, capacidade 2130 bits e 600 bytes |
| L3 | `verify_numeric.py` | mpmath 120 dps + `mpmath.iv` + dupla via (racional exato vs mpmath) e bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 listas aleatórias contra a cota de Higham, arredondamento correto e empates |
| L5 | `verify_axia.py` | `axia/testes/b0010_ieee754.ax` e `src/mecanismo.ax` reais compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: erro 8 vs 0, acumulador 8 vs 600 B, bits fixos vs mpmath 100 dps |
| L7 | `verify_regression.py` | Regressão global e auditoria independente (fora deste dossiê) |

## Mecanismo

O teste nativo `axia/testes/b0010_ieee754.ax` calcula em Axia real o
espaçamento e \(\varepsilon\) via `bits_f64`/`f64_de_bits`, confirma os dois
empates para par, executa a soma sequencial que perde oito unidades e compara
com `soma_f64` e `partes_soma_f64`, que devolvem 8 exato com 72 dígitos
(checksum 134217728, 600 bytes). `src/mecanismo.ax` implementa a soma
compensada de Neumaier em Axia e verifica que ela coincide com a soma exata
do núcleo (8.0), enquanto a soma sequencial devolve 0.0. O custo é honesto:
600 bytes de área fixa e normalização de até 71 dígitos; o mecanismo torna
exata a soma dos valores binary64 recebidos, mas não altera o arredondamento
das demais operações nem recupera erro anterior à soma.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a soma exata nativa da Axia troca a representação
intermediária (acumulador inteiro de 72 dígitos em vez de f64 único), elimina
o erro de arredondamento sequencial na cena (0 em vez de 8) e devolve o
resultado corretamente arredondado, com custo explícito de 600 bytes e
normalização limitada. O padrão IEEE 754 continua valendo para as operações
individuais; a mudança de paradigma é na acumulação exata.
