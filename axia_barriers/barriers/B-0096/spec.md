# B-0096 — Imposto de Verificação Criptográfica e Assinatura na Carga de Binários

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Imposto de Verificação Criptográfica e Assinatura na Carga de Binários

### Natureza da afirmação

Carregar um binário assinado exige verificar a assinatura e o hash do conteúdo
antes de executá-lo. Para um binário de \(S\) bytes, com hash SHA-256 a \(c\)
ciclos por byte (bloco de 64 B, 64 rodadas) e verificação de assinatura custando
\(C_{\mathrm{sig}}\) ciclos, o imposto baseline por carga é

\[
C_{\mathrm{base}} = cS + C_{\mathrm{sig}},\qquad
T_{\mathrm{base}} = \frac{C_{\mathrm{base}}}{f}.
\]

A solução Axia substitui a re-hashagem completa por uma árvore de Merkle sobre
páginas de \(P\) bytes: a carga fria paga a árvore (\(N_p-1\) nós internos,
\(N_p = S/P\)), mas recargas subsequentes só re-hasheiam as \(m\) páginas
modificadas mais os \(L=\lceil\log_2 N_p\rceil\) nós do caminho até a raiz e a
assinatura da raiz:

\[
C_{\mathrm{rec}}(m) = mPc + L\cdot 64c + C_{\mathrm{sig}},\qquad
G = \frac{C_{\mathrm{base}}}{C_{\mathrm{rec}}(m)}.
\]

O ganho é real, mas tem fronteira honesta: se todas as \(N_p\) páginas mudarem,
\(C_{\mathrm{rec}}(N_p) = C_{\mathrm{base}} + L\cdot 64c > C_{\mathrm{base}}\);
a árvore só compensa quando \(m \le N_p - \lceil 64L/P\rceil\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | tamanho do binário (cenário: 64 MiB) | \(\mathbb{N}_{>0}\) | B |
| \(b\) | tamanho do bloco SHA-256 (64) | \(\{64\}\) | B |
| \(P\) | página da árvore de Merkle (4096) | \(\mathbb{N}_{>0}\) | B |
| \(c\) | custo de hash (cenário: 10) | \(\mathbb{R}_{>0}\) | ciclos/B |
| \(C_{\mathrm{sig}}\) | verificação de assinatura (100.000) | \(\mathbb{N}_{>0}\) | ciclos |
| \(N_p=S/P\) | número de páginas (16.384) | \(\mathbb{N}_{>0}\) | — |
| \(L=\lceil\log_2 N_p\rceil\) | altura da árvore (14) | \(\mathbb{N}_{\ge0}\) | — |
| \(m\) | páginas modificadas por recarga (4) | \(\{0,\dots,N_p\}\) | — |
| \(f\) | frequência do núcleo (3) | \(\mathbb{R}_{>0}\) | GHz |

### Cenas exatas

1. \(N_{\text{blocos}} = S/64 = 1.048.576\); \(C_{\text{hash}} = cS = 671.088.640\) ciclos;
   \(C_{\text{base}} = 671.188.640\) ciclos = \(223{,}7295\) ms a 3 GHz.
2. Árvore: \(N_p = 16.384\); \(N_p-1 = 16.383\) nós; custo extra
   \(16.383 \cdot 64 \cdot 10 = 10.485.120\) ciclos; carga fria \(681.673.760\) ciclos.
3. Recarga com \(m=4\): \(4\cdot4096\cdot10 = 163.840\) + caminho \(14\cdot64\cdot10 = 8.960\)
   + \(100.000\) = \(272.800\) ciclos; ganho por recarga \(2.460{,}37\times\).
4. Amortizado em \(K=1000\) cargas: \(703{,}3\times\) (a carga fria domina).
5. Fronteira: \(m=16.384\) (todas as páginas) \(\Rightarrow 671.197.600 > 671.188.640\);
   o corte exato é \(m \le 16.383\).

### Hipóteses

- **H1:** o binário é dividido em páginas de 4 KiB alinhadas; cada nó interno
  temha o hash dos dois filhos (1 bloco de 64 B).
- **H2:** a assinatura cobre apenas a raiz de Merkle e custa \(C_{\mathrm{sig}}\)
  ciclos por carga.
- **H3:** o custo de hash é linear em bytes (\(c\) ciclos/B) e a árvore só é
  reconstruída uma vez por versão do binário.
- **H4:** recargas sucessivas não re-executam o hash de páginas intactas.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e fronteira honesta |
| L2 | `verify_symbolic.py` | SymPy/Z3: fórmulas de blocos, árvore, recarga, corte \(m\le16383\) e ganhos |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: páginas sujas, fronteiras, alegações de ganho |
| L5 | `verify_axia.py` | `axia/testes/b0096_sig_verify.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: baseline 671.188.640 vs recarga 272.800 ciclos; 3 runs |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

O teste real `axia/testes/b0096_sig_verify.ax` calcula em Axia o imposto de
verificação de um binário de 64 MiB a 3 GHz: 1.048.576 blocos, 671.088.640
ciclos de hash, 100.000 ciclos de assinatura, 16.384 páginas, 16.383 nós de
árvore e recarga incremental de 272.800 ciclos para 4 páginas sujas, com ganho
de 2.460,37× por recarga e 703,3× amortizado em 1000 cargas. O próprio teste
verifica a fronteira honesta: 16.384 páginas sujas custam 671.197.600 ciclos,
8.960 a mais que o baseline. `src/mecanismo.ax` constrói uma árvore de Merkle
real sobre 16 páginas com função de mistura aritmética determinística e
comprova que o caminho incremental (4 merges) reproduz exatamente a raiz
recalculada de forma completa (15 merges).

### Classificação honesta

`VERIFIED_BROKEN`: o imposto por recarga cai de 671.188.640 para 272.800 ciclos
(ganho 2.460×) com árvore de Merkle e cache de páginas, mas o custo de hash do
conteúdo modificado e da assinatura da raiz permanece e é explicitamente
respeitado (pior caso com todas as páginas sujas é mais lento que o baseline).
