# B-0066 — Limite de Heap de 4 GB em WASM32 e Runtimes de Navegador

## L1 — Formalização exata

**Enunciado oficial (transcrição exata do ledger):**

> Limite de Heap de 4 GB em WASM32 e Runtimes de Navegador

### Natureza da afirmação

O WASM32 usa memória linear endereçada por 32 bits, com páginas de 64 KiB e no
máximo 65.536 páginas, o que fixa o teto em \(2^{32}\) bytes (4 GiB). O modelo
residente de 6 GB não cabe nesse espaço e sofre wrap de `u32`. O mecanismo Axia
mantém o teto intacto, mas processa o modelo out-of-core em chunks de 16 MiB com
um anel de 4 tiles e 1 MiB de metadados, reduzindo o working set residente para
68.157.440 B (1.040 páginas).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(P_{\mathrm{page}}\) | tamanho de página WASM32 | \(\{65536\}\) | B |
| \(P_{\max}\) | páginas máximas | \(\{65536\}\) | página |
| \(C_{\mathrm{teto}}\) | teto de heap | \(P_{\mathrm{page}}P_{\max}=2^{32}\) | B |
| \(M\) | tamanho do modelo residente | \(\{6\,000\,000\,000\}\) | B |
| \(C_{\mathrm{tile}}\) | chunk/tile de streaming | \(\{16\cdot1024^2\}\) | B |
| \(R\) | número de tiles no anel | \(\{4\}\) | tile |
| \(M_{\mathrm{meta}}\) | metadados residentes | \(\{1024^2\}\) | B |
| \(K\) | número de chunks | \(\lceil M/C_{\mathrm{tile}}\rceil\) | chunk |

### Equações

\[
C_{\mathrm{teto}}=P_{\mathrm{page}}P_{\max}
=65536\cdot65536=2^{32}=4\,294\,967\,296\ \text{B}=4\ \text{GiB}.
\]

\[
M_{\mathrm{excesso}}=M-C_{\mathrm{teto}}
=6\,000\,000\,000-4\,294\,967\,296=1\,705\,032\,704\ \text{B},
\]
\[
M\bmod 2^{32}=1\,705\,032\,704,
\]
que é o valor do wrap `u32` do modelo.

\[
W_{\mathrm{res}}=R\,C_{\mathrm{tile}}+M_{\mathrm{meta}}
=4\cdot16\,777\,216+1\,048\,576
=68\,157\,440\ \text{B}=1040\ \text{páginas}.
\]

\[
K=\left\lceil\frac{M}{C_{\mathrm{tile}}}\right\rceil
=\left\lceil\frac{6\,000\,000\,000}{16\,777\,216}\right\rceil=358,
\qquad
M_{\mathrm{ultimo}}=M-(K-1)C_{\mathrm{tile}}=10\,533\,888\ \text{B}.
\]

Razões do cenário: \(C_{\mathrm{teto}}/W_{\mathrm{res}}=4096/65\approx63{,}0154\),
\(M/W_{\mathrm{res}}=1\,171\,875/13\,312\approx88{,}0306\), e ocupação
\(W_{\mathrm{res}}/C_{\mathrm{teto}}=65/4096\approx0{,}015869\).

### Hipóteses

- **H1:** a memória linear WASM32 tem páginas de 65.536 B e teto de 65.536
  páginas, totalizando \(2^{32}\) B.
- **H2:** o modelo ingênuo exige 6.000.000.000 B simultaneamente residentes; a
  capacidade `u32` não o representa e o valor faz wrap módulo \(2^{32}\).
- **H3:** o streaming divide o modelo em chunks de 16 MiB, mantendo no máximo um
  anel de 4 tiles mais 1 MiB de metadados no heap.
- **H4:** o working set residente deve satisfazer \(W_{\mathrm{res}}\le2^{32}\);
  o teto não é removido nem burlado.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Teto \(2^{32}\), wrap, chunks, working set e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3 provam \(65536^2=2^{32}\), wrap, \(K=358\), resto e razões |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo, dupla via e bits f64 fixos |
| L4 | `verify_adversarial.py` | 1.200 casos de \(W\) até \(10^{13}\), vários tiles/aneis, fronteiras \(2^{32}\pm1\) |
| L5 | `verify_axia.py` | `axia/testes/b0066_wasm_heap.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico com 3 execuções e bits contra mpmath |
| L7 | `verify_regression.py` | Regressão global e ledger |

## Mecanismo

O teste `axia/testes/b0066_wasm_heap.ax` calcula o teto de 4 GiB a partir de
páginas de 64 KiB, o excesso/wrap do modelo de 6 GB, o número de chunks de 16 MiB,
o último chunk e o working set de 4 tiles + 1 MiB. Saída fixa:

```
BITS 4751297606875873280 4753085463248502784 4744938233484279808 4724346377855827968 4634065444268013600 4635895081306100657 4580231189779972096
WASM 358 10533888 1040 4 6000000000
AXIA-OK
```

O mecanismo `src/mecanismo.ax` repete o cálculo para um modelo de 2.000.000.000 B
com tile de 8 MiB, anel de 2 tiles e 256 KiB de metadados: residente
17.039.360 B, 239 chunks e razão \(\approx252{,}0615\), terminando com
`MECANISMO 239 17039360 4643072643522754592` e `B0066-MECANISMO-OK`.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: o teto de heap de 4 GB do WASM32 permanece
exatamente intacto — o teste e o Z3 o impõem como limite físico. O que muda é o
paradigma de execução: em vez de exigir o modelo inteiro residente, o runtime
processa chunks out-of-core com piso de memória de 68.157.440 B (1.040 páginas),
cobrindo um modelo de 6 GB sem wrap. A barreira é quebrada por mudança de
arquitetura de memória, não por alegação de heap maior que 4 GiB.