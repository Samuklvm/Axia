# B-0071 — Fragmentação de Buffers de Ativação sob Comprimentos Dinâmicos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata do ledger):**

> Fragmentação de Buffers de Ativação sob Comprimentos Dinâmicos

### Natureza da afirmação

Buffers de ativação com comprimentos variáveis, se alocados em tamanho
potência de dois, desperdiçam memória em arredondamento. O mecanismo Axia usa
uma arena paginada de 64 KiB com política next-fit e reset por passo, enchendo
páginas sequencialmente. No cenário de 256 requisições dinâmicas, o desperdício
cai de 722.272 B para 151.552 B, a utilização sobe de \(\approx74{,}19\%\) para
\(\approx93{,}20\%\) e o ganho de memória é \(\approx1{,}256\times\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(i\) | índice da requisição | \(\{0,\ldots,255\}\) | — |
| \(\ell_i\) | comprimento dinâmico | \(1+((73i+19)\bmod512)\) | token |
| \(w\) | bytes por token | \(\{32\}\) | B/token |
| \(s_i\) | tamanho do buffer | \(32\ell_i\) | B |
| \(P\) | página da arena | \(\{64\cdot1024=65536\}\) | B |
| \(U\) | bytes úteis totais | \(\sum_i s_i\) | B |
| \(B_{\mathrm{pow2}}\) | alocação baseline | \(\sum_i 2^{\lceil\log_2 s_i\rceil}\) | B |
| \(B_{\mathrm{arena}}\) | alocação Axia | \(N_{\mathrm{pages}}P\) | B |

### Equações

No cenário fixo,
\[
\sum_i\ell_i=64\,896,\qquad
U=32\cdot64\,896=2\,076\,672\ \text{B}.
\]
O baseline arredonda cada \(s_i\) para a potência de dois seguinte:
\[
B_{\mathrm{pow2}}=\sum_{i=0}^{255}2^{\lceil\log_2 s_i\rceil}
=2\,798\,944\ \text{B},
\qquad
W_{\mathrm{pow2}}=B_{\mathrm{pow2}}-U=722\,272\ \text{B},
\]
\[
\text{util}_{\mathrm{base}}
=\frac{U}{B_{\mathrm{pow2}}}
=\frac{64\,896}{87\,467}\approx0{,}7419484.
\]
A arena next-fit mantém o estado `used` da página corrente:
\[
(\text{used},\text{pages})\leftarrow
\begin{cases}
(s_i,\ \text{pages}+1), & \text{used}=0\ \text{ou}\ \text{used}+s_i>P,\\
(\text{used}+s_i,\ \text{pages}), & \text{caso contrário},
\end{cases}
\]
com invariante \(\text{used}\le P\) e reset a cada passo. Para as 256
requisições, \(N_{\mathrm{pages}}=34\), logo
\[
B_{\mathrm{arena}}=34\cdot65\,536=2\,228\,224\ \text{B},
\quad
W_{\mathrm{arena}}=151\,552\ \text{B},
\]
\[
\text{util}_{\mathrm{Axia}}=\frac{U}{B_{\mathrm{arena}}}
=\frac{507}{544}\approx0{,}9319853,
\quad
\frac{B_{\mathrm{pow2}}}{B_{\mathrm{arena}}}
=\frac{87\,467}{69\,632}\approx1{,}2561322,
\]
\[
\frac{W_{\mathrm{pow2}}}{W_{\mathrm{arena}}}
=\frac{722\,272}{151\,552}
=\frac{22\,571}{4\,736}\approx4{,}765836.
\]
Em 4 passos, o baseline consumiria \(11\,195\,776\) B e a arena
\(8\,912\,896\) B. O maior pedido é \(32\cdot512=16\,384\) B \(\le P\).

### Hipóteses

- **H1:** cada token ocupa 32 B (8 `f32` de hidden state) e os comprimentos
  seguem a sequência determinística \(1+((73i+19)\bmod512)\).
- **H2:** o baseline arredonda cada requisição para a potência de dois
  imediatamente superior; a arena aloca páginas de 64 KiB.
- **H3:** todo pedido cabe em uma página; a política next-fit preenche a página
  corrente até que o próximo pedido não caiba.
- **H4:** a arena é reiniciada a cada passo (sem retenção entre passos), de modo
  que o custo por passo é \(N_{\mathrm{pages}}P\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Sequência, fórmulas de alocação, razões e hipóteses |
| L2 | `verify_symbolic.py` | SymPy reproduz 34 páginas e razões exatas; Z3 prova limites e invariante next-fit |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo, dupla via e bits f64 fixos |
| L4 | `verify_adversarial.py` | 1.200 sequências dinâmicas, enchimento exato e contraexemplo de pedido único |
| L5 | `verify_axia.py` | `axia/testes/b0071_activation_frag.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico com 3 execuções e bits contra mpmath |
| L7 | `verify_regression.py` | Regressão global e ledger |

## Mecanismo

O teste `axia/testes/b0071_activation_frag.ax` gera os 256 comprimentos
dinâmicos, calcula bytes úteis, alocação potência de dois, páginas next-fit,
desperdício, utilização, ganho e razão de lixo, além do total de 4 passos. Saída
fixa:

```
BITS 4701670050044575744 4703265097819095040 4702039485951508480 4604858096548439568 4606569796791882451 4608335935851863582 4617051872903178627 4684447299907092480
FRAG 256 34 16384 722272 151552 4
AXIA-OK
```

O mecanismo `src/mecanismo.ax` repete a contagem para 128 requisições: útil
931.840 B, baseline 1.267.008 B, 17 páginas totalizando 1.114.112 B, com
utilização e ganho fixados em bits, terminando com
`MECANISMO 17 1114112 4605708814510179268 4607800473689136670` e
`B0071-MECANISMO-OK`.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a fragmentação por arredondamento potência de dois é
quebrada para esta carga dinâmica ao trocar a alocação individual por arena
paginada next-fit com reset por passo, reduzindo desperdício em
\(\approx4{,}77\times\) e elevando a utilização a \(\approx93{,}2\%\). A
classificação é específica ao regime de muitos buffers por passo; para um único
pedido pequeno, uma página inteira da arena pode custar mais que a potência de
dois correspondente, e o adversarial registra esse contraexemplo.