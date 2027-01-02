# B-0101 — Gargalo de Tesselação Vetorial de UI 2D em CPU

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Gargalo de Tesselação Vetorial de UI 2D em CPU

### Natureza da afirmação

Uma interface 2D com \(F\) formas vetoriais, cada uma com \(C\) curvas cúbicas e
\(Q\) segmentos por curva, produz \(S_f = CQ\) segmentos por forma. A
tesselação completa em CPU custa \(c_s\) ciclos por segmento:

\[
S_{\mathrm{total}} = F S_f,\qquad
C_{\mathrm{frame}} = S_{\mathrm{total}} c_s,\qquad
T_{\mathrm{frame}} = \frac{C_{\mathrm{frame}}}{f}\,1000.
\]

Com orçamento de \(f_{\mathrm{alvo}}=60\) Hz (\(T_b=1000/60\) ms), o baseline
estoura o quadro. O mecanismo Axia mantém uma máscara de sujeira e
re-tesselera apenas a fração \(d\) de formas alteradas:

\[
S_{\mathrm{dirty}} = d S_{\mathrm{total}},\quad
T_{\mathrm{dirty}} = \frac{S_{\mathrm{dirty}} c_s}{f}\,1000
+ \frac{S_{\mathrm{dirty}} b_s}{BW}\,1000,\quad
G = \frac{T_{\mathrm{frame}}}{T_{\mathrm{dirty}}}.
\]

O upload dos vértices (\(b_s\) bytes por segmento) entra no custo honesto; o
ganho de segmentos é exatamente \(1/d\) quando \(d>0\), e \(d=1\) degenera ao
trabalho completo mais upload (sem ganho).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(F\) | formas vetoriais por quadro (cenário: 8.000) | \(\mathbb{N}_{>0}\) | formas |
| \(C\) | curvas cúbicas por forma (8) | \(\mathbb{N}_{>0}\) | curvas |
| \(Q\) | segmentos por curva (16) | \(\mathbb{N}_{>0}\) | segmentos |
| \(c_s\) | custo de tesselação por segmento (60) | \(\mathbb{R}_{>0}\) | ciclos |
| \(f\) | frequência da CPU (3) | \(\mathbb{R}_{>0}\) | GHz |
| \(f_{\mathrm{alvo}}\) | taxa alvo (60) | \(\mathbb{R}_{>0}\) | Hz |
| \(d\) | fração de formas sujas por quadro (0,05) | \([0,1]\) | — |
| \(b_s\) | bytes de vértices por segmento (8) | \(\mathbb{N}_{>0}\) | B |
| \(BW\) | banda de upload (10) | \(\mathbb{R}_{>0}\) | GB/s |

### Cenas exatas

1. \(S_f = 8\cdot16 = 128\) segmentos/forma;
   \(S_{\mathrm{total}} = 8000\cdot128 = 1.024.000\) segmentos/frame;
   \(C_{\mathrm{frame}} = 61.440.000\) ciclos;
   \(T_{\mathrm{frame}} = 20{,}48\) ms.
2. Orçamento de 60 Hz: \(1000/60 = 16{,}6667\) ms; estouro
   \(= 3{,}8133\) ms; teto \(= 1000/20{,}48 = 48{,}828\) fps.
3. Com \(d=0,05\): 400 formas sujas, \(51.200\) segmentos delta,
   \(1{,}024\) ms de tesselação; \(409.600\) B de vértices a 10 GB/s =
   \(0{,}04096\) ms; total \(1{,}06496\) ms, folga de \(15{,}6017\) ms no
   orçamento e ganho de \(20\times\) em segmentos.
4. Fronteira \(d=1\): \(1.024.000\) segmentos e \(8.192.000\) B de upload;
   o tempo total supera o baseline em \(0{,}8192\) ms, logo não há ganho.
5. Cenário do mecanismo: 512 formas, passo 20 na máscara \(\Rightarrow\)
   26 formas sujas, \(26\cdot128 = 3.328\) segmentos contra \(65.536\)
   completos, razão \(256/13 \approx 19{,}6923\times\) e \(5{,}078\%\) do
   trabalho.

### Hipóteses

- **H1:** cada forma tem exatamente \(C=8\) curvas e cada curva é aproximada
  por \(Q=16\) segmentos.
- **H2:** o custo de CPU é linear em segmentos, \(c_s=60\) ciclos, sem
  sobreposição entre formas.
- **H3:** apenas as formas marcadas na máscara de sujeira são re-tesseladas;
  as demais reutilizam os vértices do quadro anterior.
- **H4:** o upload de vértices ocorre a banda constante \(BW=10\) GB/s e o
  custo de consultar a máscara é desprezível.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e fronteiras \(d=0,1\) |
| L2 | `verify_symbolic.py` | SymPy/Z3: segmentos, tempo, orçamento, folga e ganho \(1/d\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: formas, máscara, upload e orçamento |
| L5 | `verify_axia.py` | `axia/testes/b0101_ui_tess.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 20,48 ms → 1,06496 ms (20× segmentos); 3 runs |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0101_ui_tess.ax` calcula em Axia os 128 segmentos por forma,
1.024.000 segmentos/frame, 61,44M ciclos, 20,48 ms/frame, o estouro de 3,813 ms
e o teto de 48,83 fps. Com máscara de sujeira de 5% (400 formas), re-tesselera
51.200 segmentos em 1,024 ms, envia 409.600 B de vértices em 0,041 ms e fecha em
1,06496 ms com folga de 15,60 ms e ganho de 20× em segmentos. `src/mecanismo.ax`
percorre 512 formas em laço e aplica a máscara `i % 20 == 0`: 26 formas sujas,
3.328 segmentos delta contra 65.536 completos, razão 19,6923× e menos de 5,1%
do trabalho.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: substitui a re-tesselação completa de toda a UI a
cada quadro por tesselação incremental guiada por máscara de sujeira, derrubando
o custo de 20,48 ms para 1,06496 ms no cenário de 5% de mudanças e mantendo o
upload de vértices explicitamente contabilizado. A vantagem escala com \(1/d\);
em quadros com todas as formas sujas não há ganho.
