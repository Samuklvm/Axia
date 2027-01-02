# B-0046 — Parede de Precisão do Acumulador em GEMV/GEMM de Baixíssima Precisão (INT2 / INT4)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Parede de Precisão do Acumulador em GEMV/GEMM de Baixíssima Precisão (INT2 / INT4)

### Natureza da afirmação

Produtos de operandos INT4 assinados \(q_w, q_x \in [-8, 7]\) satisfazem

\[
|q_w q_x| \le 64,
\]

e uma soma de \(K\) termos pode atingir \(64K\). Em \(K=1024\), o pior caso é \(\pm 65536\), mas um acumulador inteiro assinado de 16 bits cobre apenas \([-32768, 32767]\). A fronteira exata é

\[
64 \cdot 511 = 32704 \le 32767, \qquad 64 \cdot 512 = 32768 > 32767.
\]

O menor acumulador assinado de \(b\) bits com capacidade \(\mathrm{cap}(b)=2^{b-1}-1\) que comporta \(+64K\) para \(K=1024\) precisa de \(b=18\): \(\mathrm{cap}(17)=2^{16}-1=65535<65536\) e \(\mathrm{cap}(18)=2^{17}-1=131071\ge 65536\). Em ponto flutuante f32 (24 bits de mantissa), todos os inteiros até \(2^{24}=16777216\) são exatos, logo o limite de \(K\) para produtos de magnitude 64 é \(\lfloor 2^{24}/64 \rfloor=262144\).

O modelo determinístico do teste é \(q_w(r,j) = -8\) se \((13r+7j+rj)\bmod 20=0\), senão \(7\), e \(q_x(r,j) = -5\) se \((5r+11j+3)\bmod 16=0\), senão \(7\). Simulando acumulação em int16 com wrap de módulo \(2^{16}\), todas as 64 linhas de \(K=1024\) divergem do valor exato; o maior \(|\text{soma}|\) é 44800 e o checksum exato das 64 linhas é 2727550. A redução em 4 blocos de 256 com acumulador `Inteiro` (i64) nativo reproduz exatamente a soma direta.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(M\) | linhas | \(64\) (teste), \(16\) (mecanismo) | linha |
| \(K\) | termos por linha | \(1024\) | termo |
| \(q_w, q_x\) | operandos INT4 assinados | \([-8,7]\cap\mathbb{Z}\) | nível |
| \(p=q_wq_x\) | produto | \([-64,64]\cap\mathbb{Z}\) | produto |
| \(b\) | bits do acumulador assinado | \(16\) (falha), \(18\) (necessário) | bit |
| \(\mathrm{cap}(b)\) | maior inteiro positivo representável | \(2^{b-1}-1\) | — |
| \(K_{\max}^{16}\) | maior K sem overflow em int16 | \(511\) | termo |
| \(K_{\max}^{f32}\) | maior K exato em f32 | \(262144\) | termo |
| \(\text{checksum}\) | soma das 64 somas exatas | \(2727550\) | — |
| \(\text{maxabs}\) | maior \(|\text{soma}|\) exata | \(44800\) | — |

### Hipóteses

- **H1:** `qw`, `qx` e produtos são inteiros INT4 assinados; o pior produto absoluto é 64.
- **H2:** a simulação de int16 soma cada produto com wrap em \([-32768,32767]\), equivalente a reduzir módulo \(2^{16}\).
- **H3:** a matriz determinística do teste tem 64 linhas e 1024 colunas; o mecanismo usa 16 linhas.
- **H4:** o acumulador `Inteiro` da Axia é i64 exato; a redução em blocos de 256 é associativa e não altera a soma.
- **H5:** f32 tem mantissa de 24 bits; inteiros até \(2^{24}\) são exatos.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fronteiras int16/int32/f32, modelo determinístico e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3: produto ≤64, fronteira 511/512, capacidade 17/18 bits, limite f32 e checksum/blocos |
| L3 | `verify_numeric.py` | mpmath 100 dps, dupla via direto/blocos, intervalos e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.500 sequências aleatórias com wrap, fronteiras ±64K e lote determinístico |
| L5 | `verify_axia.py` | `axia/testes/b0046_acc_wall.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: int16 falha 64/64 linhas; i64 + blocos exato, checksum 2727550 |
| L7 | `verify_regression.py` | Regressão global do ledger e da suíte Axia |

## Mecanismo

`axia/testes/b0046_acc_wall.ax` gera a matriz determinística 64x1024, calcula a soma exata em `Inteiro` e a soma com wrap int16. Todas as 64 linhas divergem (100%), o maior valor absoluto é 44800, o checksum exato é 2727550, e a redução em 4 blocos de 256 reproduz a soma direta. O teste também fixa as fronteiras: 511 termos de 64 cabem em int16 (32704), 512 não cabem (32768), o menor acumulador assinado para K=1024 tem 18 bits, e o limite inteiro exato de f32 é 262144 termos. O `src/mecanismo.ax` repete o mecanismo em 16 linhas (checksum 679210, 16/16 overflow) com blocos exatos.

Saída fixa do teste (`axia/testes/b0046_acc_wall.ax`):

```
BITS 4607182418800017408 4688247212092686336 4625759767262920704 4676390078698749952 4703111780371529728
ACC 64 1024 64 44800 2727550 18
AXIA-OK
```

Saída fixa do mecanismo (`src/mecanismo.ax`):

```
MECANISMO 4607182418800017408 4694081581566918656 16 1024 16 679210
B0046-MECANISMO-OK
```

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a parede de precisão é removida trocando o acumulador int16 por um acumulador nativo `Inteiro` (i64) exato com redução em blocos, sem perda de generalidade para K=1024. O teste comprova que int16 falha em 100% das linhas determinísticas e quantifica a fronteira (511/512 termos, 18 bits, limite f32 262144). O ganho não vem de acelerar int16, mas de mudar a representação do acumulador; o custo de i64/mais largura de banda não é modelado aqui e fica declarado como limite de escopo.
