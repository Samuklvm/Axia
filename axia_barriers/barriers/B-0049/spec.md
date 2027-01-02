# B-0049 — Overhead de Tradução Binária de ISA (x86-para-ARM / Rosetta / Box64 / QEMU Tax)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Overhead de Tradução Binária de ISA (x86-para-ARM / Rosetta / Box64 / QEMU Tax)

### Natureza da afirmação

Tradutores binários dinâmicos (DBT) como Rosetta 2, Box64 e QEMU traduzem
blocos básicos x86 para código hospedeiro ARM64 em tempo de execução ou com
cache de tradução. Cada bloco traduzido executado paga dois impostos sobre o
código nativo: expansão de instruções (mapeamento de registradores, flags,
semântica de endereçamento) e despacho entre blocos traduzidos; além disso, a
primeira execução paga compilação do bloco. É um custo real de engenharia, não
uma lei física.

Modelo por iteração de laço com \(K\) blocos de \(b\) instruções cada
(\(I=Kb\) instruções por iteração), expansão \(e\) (ciclos por instrução),
despacho \(d\) ciclos por bloco/superbloco, agrupamento \(g\) blocos por
superbloco e custo de tradução a frio \(c_{\text{tr}}\) por bloco único:

\[
C_{\text{base}} = I e_0 + K d_0,\qquad
C_{\text{axia}} = I e_1 + \frac{K}{g} d_1,
\]

\[
\text{compile} = K c_{\text{tr}},\qquad
N^* = \frac{\text{compile}}{C_{\text{base}} - C_{\text{axia}}},\qquad
T_{\text{total}}(N) = N C_{\text{axia}} + \text{compile},\qquad
\tau = \frac{C}{I}.
\]

O número inteiro de superblocos é \(\lceil K/g\rceil\); no cenário \(K=64,g=8\)
são 8. A taxa \(\tau\) mede o imposto sobre o nativo (\(C_{\text{nativo}}=I\)).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(K\) | blocos básicos por iteração (64) | \(\mathbb{N}_{\ge1}\) | blocos |
| \(b\) | instruções por bloco (16) | \(\mathbb{N}_{\ge1}\) | instr/bloco |
| \(I=Kb\) | instruções por iteração (1024) | \(\mathbb{N}_{\ge1}\) | instr |
| \(e_0,e_1\) | expansão DBT baseline (1,15) / superbloco (1,08) | \(\mathbb{R}_{>1}\) | ciclos/instr |
| \(d_0,d_1\) | despacho por bloco (4) / superbloco (4) | \(\mathbb{R}_{>0}\) | ciclos |
| \(g\) | blocos encadeados por superbloco (8) | \(\mathbb{N}_{\ge1}\) | blocos |
| \(c_{\text{tr}}\) | custo de tradução por bloco único (800) | \(\mathbb{R}_{>0}\) | ciclos |
| \(C_{\text{base}},C_{\text{axia}}\) | ciclos por iteração | \(\mathbb{R}_{>0}\) | ciclos/iter |
| \(\text{compile}\) | custo a frio dos 64 blocos | \(\mathbb{R}_{>0}\) | ciclos |
| \(N^*\) | iterações de equilíbrio (break-even) | \(\mathbb{R}_{>0}\) | iter |
| \(N\) | iterações do laço | \(\mathbb{N}_{\ge1}\) | iter |
| \(\tau_0,\tau_1\) | imposto baseline / Axia sobre nativo | \(\mathbb{R}_{>1}\) | — |

### Cenário exato

\(K=64\), \(b=16\), \(I=1024\), \(e_0=1{,}15\), \(d_0=4\), \(e_1=1{,}08\),
\(d_1=4\), \(g=8\), \(c_{\text{tr}}=800\):

- \(C_{\text{base}} = 1024 \times 1{,}15 + 64 \times 4 = 1177{,}6 + 256 = 1433{,}6\) ciclos/iter;
- \(C_{\text{axia}} = 1024 \times 1{,}08 + 8 \times 4 = 1105{,}92 + 32 = 1137{,}92\) ciclos/iter;
- \(\text{compile} = 64 \times 800 = 51\,200\) ciclos; economia \(= 295{,}68\) ciclos/iter;
- \(N^* = 51200 / 295{,}68 = 173{,}160173\ldots\): 173 iterações ainda perdem
  (\(173 \times 295{,}68 = 51\,152{,}64 < 51\,200\)); 174 ganham
  (\(51\,448{,}32 > 51\,200\));
- \(\tau_0 = 1433{,}6/1024 = 1{,}4\); \(\tau_1 = 1137{,}92/1024 = 1{,}11125\);
- ganho por iteração \(= 1433{,}6/1137{,}92 = 1{,}2598425\ldots\);
- \(N=10^6\): baseline \(1\,433\,600\,000\) ciclos vs Axia \(1\,137\,971\,200\) ciclos;
- \(N=100\): baseline \(143\,360\) vs Axia \(164\,992\) ciclos (Axia 1,150893×
  mais lento — o custo a frio é real e não é escondido).

### Hipóteses

- **H1:** o laço executa os mesmos 64 blocos únicos repetidamente; traduzir uma
  vez e reutilizar o cache é válido.
- **H2:** o baseline paga \(d_0=4\) ciclos de despacho por bloco e expansão 1,15.
- **H3:** o mecanismo encadeia 8 blocos em superbloco (8 despachos por iteração)
  e reduz a expansão para 1,08 por melhor mapeamento de registradores.
- **H4:** o custo de compilação \(c_{\text{tr}}=800\) ciclos/bloco é pago uma vez
  na primeira iteração e contabilizado em \(T_{\text{total}}(N)\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: identidades \(C_0-C_1\), valores racionais exatos, break-even entre 173 e 174; Z3: desigualdades lineares do cold start |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 do teste Axia |
| L4 | `verify_adversarial.py` | ≥1.000 cenários aleatórios/fronteira com seed fixa atacando ganho, break-even e imposto mínimo |
| L5 | `verify_axia.py` | `axia/testes/b0049_isa_translation.ax` e `src/mecanismo.ax` compilados/executados via `safe_runner` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 1,4× → 1,11125×, break-even 174 iterações, 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente exigidas pelo protocolo de 7 camadas |

## Mecanismo

O teste Axia real `axia/testes/b0049_isa_translation.ax` conta despachos com
`conta_despachos(blocos, agrupar)` (laço `para bloco em intervalo(0, blocos)` e
`se bloco % agrupar == 0`) e calcula `ciclos_iter` como
`f64(k*instr_bloco)*expansao + f64(despachos)*despacho`. Compara baseline
(agrupar=1, expansão 1,15) com superblocos de 8 (expansão 1,08), calcula custo a
frio de 51\,200 ciclos, break-even, taxas sobre nativo, totais em \(10^6\) e
\(100\) iterações, afirma as fronteiras 173/174 e imprime `BITS` com bits f64
conferidos contra mpmath de 100 dígitos. `src/mecanismo.ax` repete o mecanismo
com contagem de despachos e fixa os bits de \(C_0, C_1\), break-even, ganho e
total em \(10^6\) iterações.

### Classificação honesta

`VERIFIED_BROKEN`: o imposto cai de 1,4× para 1,11125× e o ganho por iteração é
1,2598× após 174 iterações (1,26× em \(10^6\) iterações), com o custo a frio
explicitamente cobrado (em 100 iterações o mecanismo ainda é 1,1509× mais lento).
A tradução binária não é eliminada: ainda há 1,11125× de ciclos sobre o código
nativo ARM64; um port nativo AArch64 continuaria sendo o teto absoluto.
