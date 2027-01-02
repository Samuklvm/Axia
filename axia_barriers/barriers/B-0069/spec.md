# B-0069 — Fallback de Operadores Não-Suportados de NPUs de Borda para CPU

## L1 — Formalização exata

**Enunciado oficial (transcrição exata do ledger):**

> Fallback de Operadores Não-Suportados de NPUs de Borda para CPU

### Natureza da afirmação

Quando um grafo de operadores contém ops que a NPU não executa nativamente, o
runtime ingênuo faz fallback individual para a CPU, pagando ida e volta de
transferência por op não suportada. O mecanismo Axia (1) faz lowering de
operadores redutíveis em duas ops nativas de NPU e (2) agrupa as ops exclusivas
de CPU em uma partição, pagando apenas duas travessias de barramento no total.
Para o grafo de 40 ops do cenário, o custo cai de 226 para 78 unidades e o
tráfego de 48 MiB para 8 MiB.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N_{\mathrm{nat}}\) | ops nativas de NPU no baseline | \(\{34\}\) | op |
| \(n_{\mathrm{red}}\) | ops redutíveis por lowering | \(\{4\}\) | op |
| \(n_{\mathrm{cpu}}\) | ops exclusivas de CPU | \(\{2\}\) | op |
| \(c_{\mathrm{NPU}}\) | custo unitário de op NPU | \(\{1\}\) | unidade/op |
| \(c_{\mathrm{CPU}}\) | custo unitário de op CPU | \(\{4\}\) | unidade/op |
| \(c_{\mathrm{tr}}\) | custo de transferência por direção | \(\{10+4=14\}\) | unidade |
| \(T\) | tensor trafegado por transferência | \(\{4\}\) | MiB |
| \(C_{\mathrm{base}},C_{\mathrm{Axia}}\) | custo total modelado | \(\mathbb{R}_{>0}\) | unidade |

### Equações

No baseline, todas as \(u=n_{\mathrm{red}}+n_{\mathrm{cpu}}=6\) ops não
suportadas vão para a CPU, cada uma com duas transferências:
\[
C_{\mathrm{base}}
=N_{\mathrm{nat}}c_{\mathrm{NPU}}
+u\,c_{\mathrm{CPU}}
+2u\,c_{\mathrm{tr}}
=34\cdot1+6\cdot4+12\cdot14=34+24+168=226.
\]
O tráfego baseline é \(2uT=12\cdot4=48\) MiB.

No mecanismo, cada op redutível vira 2 ops NPU; as \(n_{\mathrm{cpu}}\) ops
restantes formam uma única partição de CPU, com 2 transferências totais:
\[
N_{\mathrm{NPU}}'=N_{\mathrm{nat}}+2n_{\mathrm{red}}=34+8=42,
\]
\[
C_{\mathrm{Axia}}
=N_{\mathrm{NPU}}'c_{\mathrm{NPU}}
+n_{\mathrm{cpu}}c_{\mathrm{CPU}}
+2c_{\mathrm{tr}}
=42\cdot1+2\cdot4+2\cdot14=78.
\]
O tráfego Axia é \(2T=8\) MiB. Razões:
\[
\frac{C_{\mathrm{base}}}{C_{\mathrm{Axia}}}
=\frac{226}{78}=\frac{113}{39}\approx2{,}8974359,
\qquad
\frac{48}{8}=6.
\]
A diferença é
\[
C_{\mathrm{base}}-C_{\mathrm{Axia}}
=2n_{\mathrm{red}}+2c_{\mathrm{tr}}(u-1)\ge0
\quad (u\ge1),
\]
e para \(u=0\) os dois custos coincidem.

### Hipóteses

- **H1:** ops nativas de NPU custam 1 unidade; ops de CPU custam 4 unidades.
- **H2:** cada transferência entre NPU e CPU custa \(10+T\) unidades, com
  \(T=4\) MiB, totalizando 14 unidades por direção.
- **H3:** cada op redutível é decomposta em 2 ops nativas de NPU sem mudança de
  semântica, conforme o lowering implementado no teste.
- **H4:** as ops exclusivas de CPU são agrupadas em uma partição contígua, de
  modo que só há uma transferência de entrada e uma de saída.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Contabilidade de ops, custos e transferências |
| L2 | `verify_symbolic.py` | SymPy/Z3 provam \(C_{\mathrm{base}}=226\), \(C_{\mathrm{Axia}}=78\), \(113/39\) e economia de transferências |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo, dupla via e bits f64 fixos |
| L4 | `verify_adversarial.py` | 1.200 grafos sintéticos aleatórios e fronteiras sem fallback |
| L5 | `verify_axia.py` | `axia/testes/b0069_npu_fallback.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico com 3 execuções e bits contra mpmath |
| L7 | `verify_regression.py` | Regressão global e ledger |

## Mecanismo

O teste `axia/testes/b0069_npu_fallback.ax` gera 40 operadores com a função
`codigo_op`: 34 nativos, 4 redutíveis em \(i\bmod10=2\) e 2 exclusivos de CPU
nas posições 15 e 16. Conta custos e bytes dos dois esquemas e fixa seis bits.
Saída fixa:

```
BITS 4642155684656316416 4635189178982727680 4613706864414028511 4631952216750555136 4620693217682128896 4618441417868443648
NPU 34 4 2 42 2 2
AXIA-OK
```

O mecanismo `src/mecanismo.ax` repete o experimento com 20 ops: posições 8 e 9
exclusivas de CPU, \(i\bmod5=2\) redutíveis (4 ops) e 14 nativas. O baseline
custa 206 unidades; o Axia custa 58, com 2 transferências e razão
\(206/58\approx3{,}551724\), terminando com
`MECANISMO 206 58 2 4615180190552071910` e `B0069-MECANISMO-OK`.

### Classificação honesta

`VERIFIED_BROKEN`: para este grafo, o overhead de fallback é quebrado pelo
lowering das ops redutíveis e pelo agrupamento das ops de CPU em partição única,
reduzindo custo em \(113/39\approx2{,}90\times\) e tráfego em \(6\times\). A
classificação não afirma que a NPU passe a suportar ops exclusivas de CPU; essas
continuam na CPU, apenas agrupadas para eliminar transferências redundantes.