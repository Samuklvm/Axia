# B-0070 — Imposto de Transposição de Layout de Tensores (NCHW vs NHWC / Blocked Layout)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata do ledger):**

> Imposto de Transposição de Layout de Tensores (NCHW vs NHWC / Blocked Layout)

### Natureza da afirmação

Em uma pilha de 12 camadas que alterna NCHW e NHWC, cada troca de layout exige
transpor o tensor inteiro (ler e escrever todos os bytes). O mecanismo Axia
adota um layout bloqueado nativo \([N,C/4,H,W,4]\), converte o tensor uma única
vez na ingestão e elimina as 11 transposições entre camadas, reduzindo o tráfego
de 141.295.616 B para 12.845.056 B.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N,C,H,W\) | dimensões do tensor | \(\mathbb{N}_{>0},\,4\mid C\) | elemento |
| \(E\) | número de elementos | \(NCHW\) | elemento |
| \(w\) | bytes por elemento `f32` | \(\{4\}\) | B/elemento |
| \(B_T\) | tamanho do tensor | \(wE\) | B |
| \(L\) | número de camadas | \(\{12\}\) | camada |
| \(T_{\mathrm{base}}\) | tráfego baseline em \(L-1\) transposições | \(2(L-1)B_T\) | B |
| \(T_{\mathrm{Axia}}\) | tráfego da única conversão de ingestão | \(2B_T\) | B |

### Equações

O tensor grande \([8,64,56,56]\) tem
\[
E=8\cdot64\cdot56\cdot56=1\,605\,632,
\qquad
B_T=4E=6\,422\,528\ \text{B}.
\]
Baseline com 12 camadas e alternância de layout:
\[
T_{\mathrm{base}}=(L-1)\cdot2B_T
=11\cdot2\cdot6\,422\,528
=141\,295\,616\ \text{B}.
\]
Axia:
\[
T_{\mathrm{Axia}}=2B_T=12\,845\,056\ \text{B},
\]
\[
\frac{T_{\mathrm{base}}}{T_{\mathrm{Axia}}}=L-1=11,
\qquad
T_{\mathrm{base}}-T_{\mathrm{Axia}}=128\,450\,560\ \text{B}.
\]

O layout bloqueado agrupa 4 canais consecutivos: escrevendo
\(c=4c_g+r\), \(0\le r<4\), \(0\le c_g<C/4\),
\[
\operatorname{idx}(n,c,h,w)
=\bigl(\bigl(\bigl((n(C/4)+c_g)H+h\bigr)W+w\bigr)\cdot4+r\bigr).
\]
A decodificação inversa por `%4`, `%W`, `%H`, `% (C/4)` recupera exatamente
\((n,c,h,w)\); para o tensor pequeno \([2,8,3,5]\) os 240 elementos são
mapeados bijetivamente.

### Hipóteses

- **H1:** cada tensor usa `f32` (4 B) e a pilha alterna NCHW/NHWC em cada
  camada, exigindo \(L-1\) transposições no baseline.
- **H2:** uma transposição lê e escreve o tensor completo, custando \(2B_T\)
  bytes de tráfego.
- **H3:** o layout bloqueado exige \(C\) múltiplo de 4 e mantém o tensor no
  mesmo formato entre camadas; só a ingestão paga uma conversão.
- **H4:** o tráfego entre camadas no mecanismo é zero; a conversão de ingestão
  lê e escreve \(B_T\) uma vez.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Contagem de elementos, tráfego, índice bloqueado e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3 provam \(E\), \(B_T\), tráfego \(11\times\), índice injetivo e faixa |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo, dupla via e bits f64 fixos |
| L4 | `verify_adversarial.py` | 1.200 formas 4D aleatórias, decodificação inversa e rejeição de formas inválidas |
| L5 | `verify_axia.py` | `axia/testes/b0070_tensor_layout.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico com 3 execuções e bits contra mpmath |
| L7 | `verify_regression.py` | Regressão global e ledger |

## Mecanismo

O teste `axia/testes/b0070_tensor_layout.ax` calcula o número de elementos e
bytes do tensor \([8,64,56,56]\), o tráfego de 11 transposições baseline e de
uma conversão Axia, a economia e a razão \(11\times\). Também verifica a
bijeção do layout bloqueado para \([2,8,3,5]\) (240 elementos) e fixa o índice
bloqueado 232. Saída fixa:

```
BITS 4699646948649467904 4708654147904208896 4729017103250620416 4713157747531579392 4622382067542392832 4728392580646043648 4642648265865560064 4642648265865560064
LAYOUT 12 11 1 232 240
AXIA-OK
```

O mecanismo `src/mecanismo.ax` repete a contabilidade para
\([4,32,28,28]\): 100.352 elementos, 401.408 B, 8 camadas, 7 transposições
baseline totalizando 5.619.712 B contra 802.816 B do Axia (razão \(7\times\)).
Termina com `MECANISMO 100352 5619712 802816 4619567317775286272` e
`B0070-MECANISMO-OK`.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: o imposto de transposição entre camadas é eliminado
para este modelo ao escolher um layout bloqueado nativo e converter apenas na
ingestão. A conversão de ingestão continua existindo e custa \(2B_T\); o ganho
de \(11\times\) vem de não repetir a transposição a cada troca de layout. Não há
alegação de banda infinita nem de eliminação de custo de memória.