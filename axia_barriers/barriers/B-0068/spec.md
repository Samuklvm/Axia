# B-0068 — Encerramento por Falta de Memória em Sistemas Móveis (LMK / Jetsam Ceiling)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata do ledger):**

> Encerramento por Falta de Memória em Sistemas Móveis (LMK / Jetsam Ceiling)

### Natureza da afirmação

O sistema móvel encerra o processo quando a pegada de memória excede o teto
Jetsam de 2.048 MiB. No baseline, pesos `fp16` (1.400 MiB), workspace (320 MiB)
e runtime (80 MiB) somam 1.800 MiB fixos, e o cache KV cresce linearmente a
0,12 MiB por token, cruzando o teto entre 2.066 e 2.067 tokens. O mecanismo Axia
usa pesos `int4` (350 MiB), workspace 160 MiB, runtime 64 MiB e cache KV paginado
com teto de 96 MiB, permanecendo em 670 MiB de pico e sobrevivendo a 4.096 tokens
sob o mesmo teto.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(L_{\mathrm{Jetsam}}\) | teto de memória do processo | \(\{2048\}\) | MiB |
| \(t\) | tokens decodificados | \(\mathbb{N}_{\ge0}\) | token |
| \(F_b\) | memória fixa baseline | \(\{1800\}\) | MiB |
| \(r\) | taxa de KV baseline/Axia | \(\{0{,}12=3/25\}\) | MiB/token |
| \(W_{\mathrm{int4}}\) | pesos quantizados | \(\{350\}\) | MiB |
| \(K_{\mathrm{cap}}\) | teto do KV Axia | \(\{96\}\) | MiB |
| \(P_{\mathrm{Axia}}\) | pico de memória Axia | \(\{670\}\) | MiB |
| \(t_{\mathrm{sat}}\) | token de saturação do KV | \(\{800\}\) | token |

### Equações

Baseline:
\[
F_b(t)=1800+\frac{3}{25}t,
\qquad
F_b(t)\le2048
\iff t\le\frac{6200}{3}\approx2066{,}666\ldots
\]
\[
F_b(2066)=2047{,}92\ \text{MiB}\le2048,
\qquad
F_b(2067)=2048{,}04\ \text{MiB}>2048.
\]
Logo o baseline sobrevive no máximo até 2.066 tokens e é encerrado em 2.067.

Axia:
\[
F_a(t)=350+160+64+\min\left(\frac{3}{25}t,\,96\right)
=574+\min\left(\frac{3}{25}t,\,96\right),
\]
\[
t_{\mathrm{sat}}=\frac{96}{3/25}=800,
\quad
P_{\mathrm{Axia}}=F_a(800)=F_a(4096)=670\ \text{MiB}.
\]
\[
\text{folga}=2048-670=1378\ \text{MiB},\qquad
\text{ocupação}=\frac{670}{2048}=\frac{335}{1024}
\approx0{,}3271484375.
\]
Sob estresse com workspace dobrado, \(670+160=830\le2048\) MiB.

### Hipóteses

- **H1:** o teto Jetsam do cenário é 2.048 MiB e o processo é encerrado assim
  que a pegada ultrapassa esse valor.
- **H2:** no baseline, a memória fixa é 1.800 MiB e o KV cresce 0,12 MiB por
  token sem teto de cache.
- **H3:** os pesos `int4` ocupam 350 MiB (redução de \(4\times\) sobre `fp16`),
  com workspace de 160 MiB e runtime de 64 MiB.
- **H4:** o KV Axia é paginado com teto rígido de 96 MiB, atingido em 800 tokens,
  e a memória é reavaliada a cada token.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Equações lineares, cruzamento, saturação e hipóteses |
| L2 | `verify_symbolic.py` | SymPy resolve \(t^*=6200/3\); Z3 prova fronteiras e \(F_a\in[574,670]\) |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo, dupla via e bits f64 fixos |
| L4 | `verify_adversarial.py` | 1.200 casos racionais de tetos, taxas e saturação de KV |
| L5 | `verify_axia.py` | `axia/testes/b0068_mobile_lmk.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico com 3 execuções e bits contra mpmath |
| L7 | `verify_regression.py` | Regressão global e ledger |

## Mecanismo

O teste `axia/testes/b0068_mobile_lmk.ax` procura o primeiro token em que a
pegada baseline excede 2.048 MiB, calcula saturação e pico do mecanismo Axia,
bem como folga, ocupação e estresse. Saída fixa:

```
BITS 4656722014701092864 4656721662857371976 4656722102662023086 4649104598143860736 4653775323538653184 4599565002242785280 4650511973027414016
LMK 2067 2066 800 4096
AXIA-OK
```

O mecanismo `src/mecanismo.ax` repete o modelo com teto de 1.536 MiB, fixo
baseline de 1.344 MiB e taxa de 0,1 MiB/token: o baseline cruza em 1.921 tokens
(1.536,1 MiB), enquanto o Axia fica em base 432 + teto KV 64 = 496 MiB. Termina
com `MECANISMO 4654470654692058726 4647433340469641216 4599488769436592811` e
`B0068-MECANISMO-OK`.

### Classificação honesta

`VERIFIED_BROKEN`: o encerramento por falta de memória é quebrado para este
modelo e horizonte de 4.096 tokens ao reduzir pesos com `int4` e limitar o KV a
96 MiB, com pico de 670 MiB contra teto de 2.048 MiB. A classificação não nega o
Jetsam: o teto continua valendo e é o próprio critério que o baseline viola e o
mecanismo respeita com 1.378 MiB de folga.