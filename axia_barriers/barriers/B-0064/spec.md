# B-0064 — Parede de Memória de Entidades em Mundos Abertos Densos (Entity Memory Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata do ledger):**

> Parede de Memória de Entidades em Mundos Abertos Densos (Entity Memory Wall)

### Natureza da afirmação

A afirmação modela o custo de memória de um mundo aberto denso com \(N\) entidades
persistentes quando cada entidade é guardada como um registro AoS de 16 campos
`f64` (128 B). O mecanismo Axia substitui o AoS por um diretório `i32` de 4 B por
entidade mais colunas separadas: 36 B de estado quente para as \(H\) entidades
ativas e 24 B de estado frio para as demais. Para respeitar o orçamento de 64 MiB
sem perder precisão geométrica, os campos contínuos são quantizados em Q16.16.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | número total de entidades | \(\mathbb{N}_{>0}\) | entidade |
| \(H\) | entidades no conjunto quente | \(0\le H\le N\) | entidade |
| \(B_{\mathrm{AoS}}\) | bytes por entidade em AoS | \(\{128\}\) | B/entidade |
| \(b_d\) | diretório por entidade | \(\{4\}\) | B/entidade |
| \(b_q\) | colunas quentes por entidade | \(\{36\}\) | B/entidade |
| \(b_f\) | colunas frias por entidade | \(\{24\}\) | B/entidade |
| \(B_{\mathrm{orc}}\) | orçamento de memória | \(\{64\cdot 1024^2\}\) | B |
| \(Q\) | escala Q16.16 | \(\{2^{16}=65536\}\) | contagem/LSB |
| \(e_{\max}\) | erro absoluto máximo de quantização | \([0,1/Q)\) | unidade do campo |

### Equações

\[
S_{\mathrm{AoS}}(N)=128N,
\qquad
S_{\mathrm{Axia}}(N,H)=4N+36H+24(N-H)=28N+12H.
\]

\[
S_{\mathrm{AoS}}-S_{\mathrm{Axia}}=100N-12H\ge 88N>0
\quad (N>0,\;0\le H\le N).
\]

\[
q=\operatorname{trunc}(Q x)\in\mathbb{Z},\qquad
x_{\mathrm{enc}}=\frac{q}{Q},\qquad
|x-x_{\mathrm{enc}}|<\frac{1}{Q}.
\]

Cenário fixo: \(N=2\,000\,000\), \(H=4\,096\),
\(S_{\mathrm{AoS}}=256\,000\,000\) B,
\(S_{\mathrm{Axia}}=56\,049\,152\) B,
\(B_{\mathrm{orc}}=67\,108\,864\) B,
ocupação \(=109471/131072\approx0{,}83482\),
razão AoS/Axia \(=500000/109471\approx4{,}5674\),
economia \(=11\,059\,712\) B. O pior erro observado nos 256 valores de
sondagem é \(1{,}5136718751307399\times10^{-5}<1/65536\).

### Hipóteses

- **H1:** o AoS ingênuo usa exatamente 128 B por entidade (16 campos `f64`).
- **H2:** o diretório é um `i32` por entidade; no máximo \(H=4096\) entidades
  recebem colunas quentes e as demais usam colunas frias.
- **H3:** a quantização Q16.16 trunca para zero, logo o erro é não negativo e
  estritamente menor que \(1/Q\).
- **H4:** as colunas quentes e frias são mutuamente exclusivas por entidade, de
  modo que o custo total é \(4N+36H+24(N-H)\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Enunciado exato, variáveis, identidades algébricas e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3 provam \(S_{\mathrm{Axia}}=28N+12H\), folga \(\ge88N\), cenário e erro Q16.16 |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo `mp.iv`, dupla via e bits f64 fixos |
| L4 | `verify_adversarial.py` | 1.200 casos aleatórios, fronteiras de orçamento e rejeição de over-claim |
| L5 | `verify_axia.py` | `axia/testes/b0064_entity_mem.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 3 execuções, bits f64 contra mpmath 100 dps |
| L7 | `verify_regression.py` | Ledger `--check`, determinismo e regressão global da suíte |

## Mecanismo

O teste real `axia/testes/b0064_entity_mem.ax` calcula os dois modelos de memória
em contadores inteiros, executa a quantização Q16.16 sobre 256 amostras e fixa os
bits `f64` das seis grandezas do cenário. A saída fixa é:

```
BITS 4732865943703650304 4722791599694675968 4616828475821778309 4605698009383043072 4712199248270065664 4535052767168823296
ENTIDADES 2000000 4096 8000000 147456 47901696 872413
AXIA-OK
```

O mecanismo `src/mecanismo.ax` repete a contabilidade para \(N=100\,000\) e
\(H=2\,048\): AoS \(=12\,800\,000\) B, Axia \(=2\,824\,576\) B, razão
\(\approx4{,}53165\), ocupação \(\approx0{,}67343\), e termina com
`MECANISMO 100000 2048 12800000 2824576 4616788206793919938 4604240950317809664`
e `B0064-MECANISMO-OK`. Nada é mock: ambos são compilados pelo compilador nativo
Axia e executados com asserções.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a parede de 128 B/entidade é quebrada para este
cenário ao trocar o layout AoS por SoA com diretório, separação quente/frio e
Q16.16, cabendo em 64 MiB com 11.059.712 B de folga. A classificação não nega a
física de memória: o gasto de bytes continua sendo contado e o orçamento é
respeitado explicitamente.