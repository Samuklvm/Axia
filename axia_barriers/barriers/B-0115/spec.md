# B-0115 — Contenção de Interrupções MSI-X em CPUs com Poucos Núcleos Físicos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Contenção de Interrupções MSI-X em CPUs com Poucos Núcleos Físicos

### Natureza da afirmação

Um dispositivo com \(Q=64\) vetores MSI-X gera \(\lambda=200{.}000\)
interrupções/s, cada uma custando \(s=4\,\mu s\) de serviço. Com \(C=2\) núcleos
físicos, o modelo de fila \(M/D/1\) por núcleo dá utilização
\(\rho=\lambda_{\mathrm{núcleo}}s\) e espera média:

\[
W_q(\rho)=\frac{\rho\,s}{2(1-\rho)},\qquad
W = W_q + s = s\left(1+\frac{\rho}{2(1-\rho)}\right),\qquad \rho<1.
\]

Todos os 64 vetores em um núcleo (baseline) dão \(\rho=0{,}8\), \(W_q=8\,\mu s\),
\(W=12\,\mu s\). O balanceamento em 2 núcleos reduz \(\rho\) a 0,4
(\(W=5{,}333\,\mu s\), ganho 2,25×). A coalescência \(K=4\) em 1 núcleo corta
\(\lambda\) para 50.000/s (\(\rho=0{,}2\), \(W=4{,}5\,\mu s\)). O mecanismo Axia
combina steering round-robin dos 64 vetores em 2 núcleos com moderação \(K=4\):
\(\lambda_{\mathrm{núcleo}}=25.000\)/s, \(\rho=0{,}1\), \(W_q=0{,}2222\,\mu s\),
\(W=4{,}2222\,\mu s\), ganho \(54/19\approx2{,}8421\times\). Piso físico:
\(W\ge s=4\,\mu s\) e \(\rho<1\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(Q\) | vetores MSI-X (64) | \(\mathbb{Z}_{>0}\) | vetor |
| \(\lambda\) | taxa agregada de interrupções (200.000) | \(\mathbb{R}_{>0}\) | s⁻¹ |
| \(s\) | tempo de serviço por interrupção (4) | \(\mathbb{R}_{>0}\) | µs |
| \(C\) | núcleos físicos disponíveis (2) | \(\mathbb{Z}_{>0}\) | núcleo |
| \(K\) | fator de coalescência (4) | \(\mathbb{Z}_{>0}\) | — |
| \(\rho\) | utilização por núcleo \(\lambda_{\mathrm{núcleo}}s\) | \([0,1)\) | — |
| \(W_q\) | espera média em fila \(M/D/1\) | \(\mathbb{R}_{\ge0}\) | µs |
| \(W\) | latência média total \(W_q+s\) | \(\mathbb{R}_{>0}\) | µs |

### Hipóteses

- **H1:** chegadas modeladas por \(M/D/1\) por núcleo com serviço determinístico
  \(s\); estabilidade exige \(\rho<1\).
- **H2:** baseline liga todos os vetores a 1 núcleo; o mecanismo distribui
  round-robin (32 vetores/núcleo) e agrupa \(K=4\) interrupções por vetor.
- **H3:** a coalescência divide a taxa efetiva por \(K\) sem alterar \(s\).
- **H4:** a latência total é espera em fila mais serviço; \(W\ge s\) sempre.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, unidades, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(W_q\), cenários 12; 16/3; 9/2; 38/9 µs e ganhos 9/4, 8/3, 54/19 |
| L3 | `verify_numeric.py` | mpmath 100 dps + intervalo + dupla via e bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos de fila, vetores, fronteiras e sobrecarga |
| L5 | `verify_axia.py` | `axia/testes/b0115_msix_contention.ax` + `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 12→4,2222 µs (2,8421×), bits fixos |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0115_msix_contention.ax` distribui de fato os 64 vetores entre 2
núcleos por `v % 2` (32 em cada), calcula \(\rho\), \(W_q\) e \(W\) para o
baseline (12 µs), o balanceamento puro (5,333 µs, ganho 2,25×), a coalescência
em 1 núcleo (4,5 µs) e o mecanismo combinado (25.000/s por núcleo, \(\rho=0{,}1\),
\(W_q=2/9\,\mu s\), \(W=38/9\,\mu s\), ganho 54/19), além da fronteira de
sobrecarga 500.000/s em 1 núcleo (\(\rho=2\)). `src/mecanismo.ax` repete o
steering acumulando a carga por núcleo em laço até 25.000/s e afirma a
latência e o ganho. Tudo com `afirmar` e bits f64 fixos no compilador nativo.

### Classificação honesta

`VERIFIED_BROKEN`: a contenção MSI-X cai de 12 µs para 4,2222 µs (ganho
2,8421×) com steering + coalescência, e o piso de serviço \(s=4\,\mu s\) e a
estabilidade \(\rho<1\) permanecem explícitos; acima de \(C\cdot K/s\) a fila
não tem solução finita.
