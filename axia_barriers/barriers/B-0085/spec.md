# B-0085 — Parede de Decodificação de Vídeo em Software (AV1 / VVC Sem Decodificador Dedicado)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Parede de Decodificação de Vídeo em Software (AV1 / VVC Sem Decodificador Dedicado)

### Natureza da afirmação

Um quadro 4K AV1 (\(3840\times2160\)) é dividido em superblocos de
\(64\times64\) pixels. O número de superblocos é

\[
N_{\text{sb}} = \left\lceil\frac{3840}{64}\right\rceil
                 \left\lceil\frac{2160}{64}\right\rceil
               = 60 \times 34 = 2040.
\]

Se cada superbloco custa \(c_{\text{sb}}=48\,000\) ciclos e a CPU roda a
\(f=2{,}4\) GHz, o custo serial por quadro e a taxa são

\[
C = N_{\text{sb}}\,c_{\text{sb}} = 97{,}920{,}000\ \text{ciclos}, \qquad
t_{\text{serial}} = \frac{C}{f} = 0{,}0408\ \text{s}, \qquad
\text{fps}_{\text{serial}} = \frac{1}{t_{\text{serial}}} = \frac{1250}{51}
\approx 24{,}5098.
\]

A decodificação em software com um único thread fica, portanto, abaixo de
60 fps. O mecanismo de tile-wavefront paraleliza uma fração \(p\) do
trabalho com sobrecarga desprezível; pelo modelo de Amdahl, com \(T\)
threads:

\[
S(T) = \frac{1}{(1-p) + p/T}, \qquad
t(T) = \frac{t_{\text{serial}}}{S(T)}, \qquad
\text{fps}(T) = \text{fps}_{\text{serial}}\,S(T).
\]

No cenário, \(p=22/25=0{,}88\) e a fração serial é \(s=3/25=0{,}12\).
Então \(S(3)=75/31\approx2{,}41935\) e
\(\text{fps}(3)=59{,}2979<60\) (3 threads são insuficientes);
\(S(4)=50/17\approx2{,}94118\), \(t(4)=867/62500=0{,}013872\) s e
\(\text{fps}(4)=62500/867\approx72{,}0877\ge60\). O número contínuo mínimo
de threads resolve \(\text{fps}(T)=60\), isto é,
\(S(T)=60/\text{fps}_{\text{serial}}=306/125=2{,}448\):

\[
T_{\min} = \frac{p\,r}{1-r\,(1-p)} = \frac{6732}{2207}
\approx 3{,}0503 \in (3,4),
\]

logo o menor inteiro é \(\lceil T_{\min}\rceil=4\). O limite assintótico é
\(S(T)\to 1/(1-p)=25/3\approx8{,}333\times\) quando \(T\to\infty\).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N_{\text{sb}}=2040\) | superblocos \(64\times64\) em 4K (60×34) | \(\mathbb{N}_{>0}\) | — |
| \(c_{\text{sb}}=48\,000\) | ciclos por superbloco | \(\mathbb{N}_{>0}\) | ciclos |
| \(f=2{,}4\times10^9\) | frequência da CPU | \(\mathbb{R}_{>0}\) | Hz |
| \(C=N_{\text{sb}}c_{\text{sb}}\) | ciclos por quadro (97,92 M) | \(\mathbb{N}_{>0}\) | ciclos |
| \(t_{\text{serial}}=C/f\) | tempo serial por quadro (40,8 ms) | \(\mathbb{R}_{>0}\) | s |
| \(\text{fps}_{\text{serial}}=1/t_{\text{serial}}\) | taxa serial (24,5098 fps) | \(\mathbb{R}_{>0}\) | 1/s |
| \(p=22/25\) | fração paralelizável (0,88) | \((0,1)\) | — |
| \(s=1-p=3/25\) | fração serial (0,12) | \((0,1)\) | — |
| \(T\) | número de threads | \(\mathbb{N}_{\ge1}\) | — |
| \(S(T)=1/(s+p/T)\) | speedup de Amdahl (75/31 em T=3; 50/17 em T=4) | \(\mathbb{R}_{>0}\) | — |
| \(t(T)=t_{\text{serial}}/S(T)\) | tempo por quadro (13,872 ms em T=4) | \(\mathbb{R}_{>0}\) | s |
| \(\text{fps}(T)\) | taxa com \(T\) threads (72,0877 fps em T=4) | \(\mathbb{R}_{>0}\) | 1/s |
| \(T_{\min}=6732/2207\) | threads contínuos para 60 fps (3,0503) | \(\mathbb{R}_{>0}\) | — |

### Hipóteses

- **H1:** o quadro 4K é coberto por 60 colunas × 34 linhas de superblocos
  de 64×64 (a última linha cobre 48 pixels de altura), totalizando 2040
  superblocos; cada superbloco custa 48 000 ciclos na decodificação serial.
- **H2:** a CPU opera a 2,4 GHz, sem turbo, e o custo de um quadro é
  \(C=97{,}920{,}000\) ciclos; não há decodificador de hardware dedicado.
- **H3:** o tile-wavefront paraleliza 88% do trabalho com speedup de
  Amdahl \(S(T)=1/(0{,}12+0{,}88/T)\), sem dependências de quadro ou
  sobrecarga de sincronização além da fração serial.
- **H4:** o alvo é 60 fps; o modelo é determinístico e o número de threads
  é inteiro.

### Cenas exatas

1. **Serial (1 thread):** 40,8 ms/quadro, 24,5098 fps, abaixo de 60.
2. **3 threads:** \(S(3)=75/31\), 59,2979 fps — ainda abaixo de 60.
3. **4 threads:** \(S(4)=50/17\), \(t(4)=13{,}872\) ms, 72,0877 fps —
   quebra a parede de 60 fps.
4. **Limiar contínuo:** \(T_{\min}=6732/2207\approx3{,}0503\), logo o
   menor número inteiro de threads é 4; \(T=3\) não basta.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(S(T)\), \(dS/dT>0\), limite \(1/s\), frações exatas da cena, \(fps(3)<60\le fps(4)\), \(3<T_{\min}<4\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios \((p,\text{fps}_{\text{serial}},T)\), busca bruta vs \(T_{\min}\), fronteiras e tetos de speedup |
| L5 | `verify_axia.py` | `axia/testes/b0085_av1_software_decode.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: laço de linhas/colunas conta 2040 SB, varredura \(T=1\ldots8\), baseline 40,8 ms vs 4 threads 13,872 ms, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria (executada pelo auditor) |

## Mecanismo

O teste Axia real `axia/testes/b0085_av1_software_decode.ax` conta os
superblocos em dois laços aninhados (34 linhas × 60 colunas = 2040),
calcula `ciclos = 97920000`, \(t_{\text{serial}}\), \(\text{fps}_{\text{serial}}\)
e afirma que o serial não alcança 60 fps. Implementa
`speedup_amdahl(p, threads)` e varre `th` de 1 a 8, afirmando que todo
\(T<4\) fica abaixo de 60 fps e registrando o primeiro \(T\) que atinge o
alvo (`t_min == 4`). Fixa então \(S(3)\), \(S(4)\), fps correspondentes,
\(t(4)\), o limiar contínuo e os bits f64 na linha `BITS`. O
`src/mecanismo.ax` refaz a contagem de 2040 superblocos, a varredura de
threads, afirma `t_min == 4`, \(72{,}0<\text{fps}<72{,}2\) e
\(0{,}0138<t_4<0{,}0139\), e imprime os bits de \(S(4)\), fps(4), \(t(4)\)
e o inteiro 4 na linha `MECANISMO`.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a afirmação de que a decodificação AV1 4K em
software não atinge 60 fps é verdadeira para execução serial (24,51 fps),
mas o modelo muda quando o quadro é decodificado por tile-wavefront em 4
threads, alcançando 72,09 fps (ganho de 2,94×). A parede não é abolida: a
fração serial de 12% limita o speedup a \(25/3\times\) e 3 threads ainda
falham; o limite de Amdahl e o custo de 97,92 M de ciclos por quadro
permanecem explícitos.
