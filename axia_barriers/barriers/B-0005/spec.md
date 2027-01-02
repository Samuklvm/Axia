# B-0005 — Lei de Amdahl

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Lei de Amdahl

### Natureza da afirmação

A Lei de Amdahl modela o ganho de desempenho de uma carga de trabalho de tamanho
fixo ao paralelizá-la em \(p\) processadores, quando uma fração \(s=1-f\) do
tempo de execução é estritamente serial e a fração \(f\) é perfeitamente
paralelizável:

\[
S(p)=\frac{1}{s+\frac{f}{p}}=\frac{p}{1+(p-1)s}=\frac{p}{(1-f)p+f},
\qquad E(p)=\frac{S(p)}{p}.
\]

O limite assintótico é \(S_\infty=\lim_{p\to\infty}S(p)=1/s\). A barreira é um
teto de engenharia real para uma dada decomposição serial: acelerar além de
\(1/s\) exige reduzir \(s\), não adicionar processadores. O mecanismo Axia
ataca exatamente essa hipótese: substitui a fase serial por uma redução
paralela, reduzindo \(s\) em 10× e elevando o teto de 20× para 200×.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(f\) | fração paralelizável do trabalho (cenário: \(0{,}95\)) | \([0,1)\) | adimensional |
| \(s=1-f\) | fração serial (cenário: \(0{,}05\)) | \((0,1]\) | adimensional |
| \(p\) | número de processadores (cenário: \(16,64,256\)) | \(\mathbb{N}_{\ge1}\) | — |
| \(S(p)\) | speedup em relação a 1 processador | \(\mathbb{R}_{>0}\) | adimensional |
| \(S_\infty=1/s\) | teto assintótico (cenário: \(20\)) | \(\mathbb{R}_{>0}\) | adimensional |
| \(E(p)=S(p)/p\) | eficiência paralela | \((0,1]\) | adimensional |
| \(T\) | speedup alvo (cenário: \(19\)) | \([1,1/s)\) | adimensional |
| \(p(T)=\frac{T(1-s)}{1-Ts}\) | processadores mínimos para o alvo | \(\mathbb{N}_{\ge1}\) | — |

Cena ilustrativa exata: \(f=19/20\), \(s=1/20\). Então
\(S(16)=64/7\approx9{,}142857\), \(S(64)=1280/83\approx15{,}421687\),
\(S(256)=1024/55\approx18{,}618182\), \(S_\infty=20\),
\(E(16)=4/7\approx0{,}571429\), e o alvo \(T=19\) exige exatamente
\(p=19\cdot0{,}95/(1-19\cdot0{,}05)=361\) processadores.

### Hipóteses

- **H1 (carga fixa):** o trabalho total não cresce com \(p\); a parte serial
  executa em 1 processador e a parte paralela divide-se perfeitamente.
- **H2 (sem sobrecarga):** não há custo de comunicação, sincronização ou
  contenção; \(S(1)=1\).
- **H3 (frações constantes):** \(f\) e \(s\) independem de \(p\) na decomposição
  considerada.
- **H4 (alvo viável):** \(T<1/s\); para \(T\ge1/s\) não existe \(p\) finito.

## Mecanismo

No núcleo Axia, `axia/testes/b0005_amdahl.ax` implementa a lei em funções
reais `speedup_amdahl(f,p)` e um laço de 1 a 256 que verifica
monotonicidade estrita, \(S(p)\le p\) e \(S(p)\le1/s\), além de calcular e
fixar os bits f64 de \(S(16)\), \(S(64)\), \(S(256)\), \(S_\infty\), \(E(16)\) e
\(p(19)=361\). `axia_barriers/barriers/B-0005/src/mecanismo.ax` executa a
hipótese alterada: reduzir a fração serial \(s:0{,}05\to0{,}005\) (por
redução paralela no lugar do prefixo serial) eleva \(S(16)\) de
\(9{,}142857\) para \(14{,}883721\) e o teto de \(20\times\) para
\(200\times\), ganho de \(1{,}628\times\) em \(p=16\). O programa calcula as
expressões e afirma as desigualdades; os padrões f64 são conferidos por
`verify_axia.py` e `benchmark_axia.py` contra referências mpmath de 100
dígitos.

### Classificação honesta

`VERIFIED_BROKEN`: o gargalo de engenharia da fração serial é quebrado de
frente na carga específica reduzindo-se \(s\) por reformulação algorítmica
(ganho real verificado nos contadores), mas a identidade matemática
\(S(p)\le\min(p,1/s)\) permanece válida e é explicitamente respeitada pelos
testes — não se alega violar a lei, e sim remover a fração serial que a
limitava.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, domínios, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | Identidades SymPy de \(S(p)\), derivadas, inversa e limite; Z3 para cotas e \(p(T)\) |
| L3 | `verify_numeric.py` | mpmath 100 dps, `mpmath.iv`, dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios e fronteiras contra as cotas de Amdahl |
| L5 | `verify_axia.py` | Compila/executa `b0005_amdahl.ax` e `src/mecanismo.ax`; controle negativo |
| L6 | `benchmark_axia.py` | Tipo A determinístico: baseline \(s=0{,}05\) vs mecanismo \(s'=0{,}005\) |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |
