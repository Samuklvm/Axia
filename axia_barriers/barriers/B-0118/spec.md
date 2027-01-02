# B-0118 — Overhead de Emulação de Camadas de Compatibilidade (Wine / Proton / WSL2 Memory Tax)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Overhead de Emulação de Camadas de Compatibilidade (Wine / Proton / WSL2 Memory Tax)

### Natureza da afirmação

Camadas de compatibilidade pagam dois impostos simultâneos: memória residente
duplicada e tradução de syscalls/APIs. No cenário modelado:

\[
M_{\mathrm{WSL2}} = 512 + 2048 = 2560\ \text{MB},\qquad
M_{\mathrm{Proton}} = 350 + 180 = 530\ \text{MB},
\]
\[
M_{\mathrm{nativo}} = 64 + 64 = 128\ \text{MB},\qquad
t_{\mathrm{sys}} = \{120,\ 90,\ 25\}\ \text{ns}.
\]

Para \(N=200{.}000\) syscalls/s durante \(T=60\) s (\(12.000.000\) chamadas):

\[
C = \frac{N\,t_{\mathrm{sys}}\,T}{10^9}\ \text{s},\qquad
\text{taxa\_CPU} = \frac{N\,t_{\mathrm{sys}}}{10^7}\ \%.
\]

WSL2: 2560 MB e 1,44 s (2,4% de um núcleo); Proton: 530 MB e 1,08 s (1,8%);
nativo: 128 MB e 0,30 s (0,5%). A memória cai 20× vs WSL2 (2432 MB salvos) e
4,140625× vs Proton; o caminho nativo elimina 79,1667% do tempo de syscall do
WSL2 (19 ms/s, 1,14 s/min). A barreira é um custo de engenharia real: binários
fechados para Windows continuam exigindo camada; o mecanismo só atua quando há
caminho nativo equivalente.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(M_{\mathrm{WSL2}}\) | 512 fixo + 2048 cache duplicado (2560) | \(\mathbb{R}_{>0}\) | MB |
| \(M_{\mathrm{Proton}}\) | 350 prefixo/runtime + 180 shaders (530) | \(\mathbb{R}_{>0}\) | MB |
| \(M_{\mathrm{nativo}}\) | 64 runtime + 64 metadados (128) | \(\mathbb{R}_{>0}\) | MB |
| \(N\) | chamadas por segundo (200.000) | \(\mathbb{Z}_{>0}\) | s⁻¹ |
| \(t_{\mathrm{sys}}\) | custo por syscall (120 / 90 / 25) | \(\mathbb{R}_{>0}\) | ns |
| \(T\) | janela (60) | \(\mathbb{R}_{>0}\) | s |
| \(C\) | tempo de CPU na janela (1,44 / 1,08 / 0,30) | \(\mathbb{R}_{>0}\) | s |
| \(\text{taxa}\) | overhead em % de 1 núcleo (2,4 / 1,8 / 0,5) | \(\mathbb{R}_{>0}\) | % |

### Hipóteses

- **H1:** WSL2 duplica o page cache do conjunto de 2048 MB entre Windows e
  Linux, além de 512 MB fixos de kernel/init da VM.
- **H2:** Proton/Wine carrega 350 MB de prefixo/runtime e 180 MB de cache de
  shaders; a tradução de API custa 90 ns por chamada.
- **H3:** o caminho nativo usa 64 MB de runtime + 64 MB de metadados e syscall
  de kernel a 25 ns.
- **H4:** a carga é 200.000 syscalls/s constantes por 60 s; a taxa de CPU é a
  fração de um núcleo ocupada apenas pela tradução.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, unidades, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: 2560/530/128 MB, razões 20 e 265/64, 1,44/1,08/0,30 s, 79,1667% |
| L3 | `verify_numeric.py` | mpmath 100 dps + intervalo + dupla via e bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 configs de memória, latências, chamadas e janelas |
| L5 | `verify_axia.py` | `axia/testes/b0118_compat_tax.ax` + `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 2560→128 MB (20×), 1,44→0,30 s |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0118_compat_tax.ax` contabiliza a memória das três pilhas
(2560, 530, 128 MB), calcula as razões exatas 20× e 4,140625×, e executa um
laço real de 200.000 iterações acumulando em inteiros os nanossegundos de cada
syscall (24.000.000 ns WSL2, 18.000.000 ns Proton, 5.000.000 ns nativo),
derivando 24/18/5 ms por segundo, 1,44/1,08/0,30 s por minuto e 2,4%/1,8%/0,5%
de um núcleo. `src/mecanismo.ax` repete o laço de 200.000 chamadas comparando
WSL2 (120 ns) e nativo (25 ns): 19 ms/s economizados e razão de memória 20×
(79,1667% do tempo de tradução eliminado). Ambos usam o compilador nativo Axia
e bits f64 fixos.

### Classificação honesta

`VERIFIED_BROKEN`: quando existe build nativo, a taxa de memória cai de
2560 MB para 128 MB (20×) e o custo de tradução de syscalls do WSL2 cai 4,8×
(120→25 ns, 1,14 s de CPU/minuto economizados). Escopo honesto: binários
fechados sem código-fonte continuam dependendo de Wine/Proton/WSL2; o ganho
não é automático para qualquer software.
