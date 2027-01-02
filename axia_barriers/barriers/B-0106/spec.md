# B-0106 — Custo de Skinning Acima de 4 Ossos por Vértice

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Custo de Skinning Acima de 4 Ossos por Vértice

### Natureza da afirmação

O skinning linear de vértices aplica uma matriz de osso \(4\times4\) por
influência. Cada influência custa \(16\) multiplicações e \(12\) adições
(\(28\) FLOP) mais \(8\) FLOP de multiplicação pelo peso e acumulação, total
\(c_1=36\) FLOP por osso; há ainda \(c_0=24\) FLOP fixos por vértice
(transformação de posição/projeção). Em GPUs cujo estado fixo carrega apenas
\(4\) matrizes de osso por passe, \(K>4\) influências obrigam a dividir o
vertex shader em \(p(K)=\lceil K/4\rceil\) passes. O modelo baseline repete o
shader completo por passe:

\[
C_{\text{split}}(K) = V\,p(K)\,(c_0+4c_1), \qquad
p(K)=\left\lceil\frac{K}{4}\right\rceil,
\]

enquanto o mecanismo de passe único com paleta em array uniforme (ou
vertex shader com loop sobre ossos) executa todos os ossos numa passada:

\[
C_{\text{single}}(K) = V\,(c_0 + K c_1), \qquad
\frac{C_{\text{single}}(K)}{C_{\text{split}}(4)} = \frac{c_0+Kc_1}{c_0+4c_1}.
\]

Com \(c_0=24, c_1=36\), a razão linear é \((24+36K)/168\); em \(K=8\) vale
\(312/168=13/7\approx1{,}857142857\), contra \(2\) do split — o passe único
elimina o degrau de \(2\times\) e ainda economiza \(14/13\approx1{,}076923\)
em relação ao split.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(V\) | vértices por quadro (cenário: 60.000) | \(\mathbb{N}_{\ge1}\) | vértices |
| \(K\) | ossos por vértice (cenário: 8, acima de 4) | \(\mathbb{N}_{\ge1}\) | ossos |
| \(c_0\) | custo fixo por vértice (\(24\)) | \(\mathbb{R}_{>0}\) | FLOP |
| \(c_1\) | custo por osso (\(16+12+8=36\)) | \(\mathbb{R}_{>0}\) | FLOP |
| \(p(K)\) | passes do split \(\lceil K/4\rceil\) | \(\mathbb{N}_{\ge1}\) | passes |
| \(S\) | throughput de vertex shader (cenário: \(1{,}2\times10^9\)) | \(\mathbb{R}_{>0}\) | FLOP/s |
| \(B_{60}\) | orçamento por quadro a 60 fps \(=S/60\) (\(20\times10^6\)) | \(\mathbb{R}_{>0}\) | FLOP/quadro |
| \(\text{stride}\) | bytes por vértice (32: pos 12 + normal 12 + uv 8) | \(\mathbb{N}_{\ge1}\) | B |

### Cenas exatas

1. **Baseline \(K=4\):** \(C=V\cdot168=10\,080\,000\) FLOP/quadro;
   \(fps=S/C=2500/21\approx119{,}05\); 1 passe; \(1{,}92\) MB de vértices.
2. **Split \(K=8\):** \(p=2\), \(C=60\,000\cdot2\cdot168=20\,160\,000\) FLOP
   (\(2\times\) o baseline), \(120\,000\) buscas de vértice, \(3{,}84\) MB;
   \(fps=1250/21\approx59{,}5238<60\) — colapsa abaixo do alvo de 60 fps
   porque \(20{,}16\times10^6>20\times10^6=B_{60}\).
3. **Mecanismo passe único \(K=8\):** \(C=60\,000\cdot(24+288)=18\,720\,000\)
   FLOP (\(13/7\) do baseline), \(60\,000\) buscas, \(1{,}92\) MB;
   \(fps=2500/39\approx64{,}1026>60\). Ganho sobre o split \(=20{,}16/18{,}72=14/13\).
4. **Cobertura a 60 fps:** o split admite \(K_{\max}=4\) (5 ossos já custam
   2 passes \(=20{,}16\)M \(>20\)M); o passe único admite \(K_{\max}=\lfloor232/27\rfloor=8\)
   (9 ossos custam \(21{,}6\)M). O mecanismo dobra a cobertura de ossos.

### Hipóteses

- **H1 (skinning linear rígido):** cada osso contribui com uma matriz afim
  \(4\times4\); \(16\) multiplicações + \(12\) adições + \(8\) FLOP de peso.
- **H2 (limite de 4 ossos por passe):** o estado gráfico baseline só indexa 4
  matrizes por passe; \(K>4\) exige \(p=\lceil K/4\rceil\) passadas.
- **H3 (GPU limitada por shader):** \(S=1{,}2\) GFLOP/s é o teto de trabalho
  de vértice; setup/raster não são o gargalo desta cena.
- **H4 (um passe único viável):** a paleta pode ser carregada em array
  uniforme/ SSBO e iterada por osso no vertex shader, sem refetch de vértice.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: razão linear \((2+3K)/14\), \(13/7\), \(14/13\), fps \(2500/21,1250/21,2500/39\), \(K_{\max}=232/27\); Z3: passos de \(\lceil K/4\rceil\) e orçamento |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 configurações aleatórias: passes, custos, razões, monotonicidade, \(K_{\max}\), fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0106_skinning_bones.ax` e `src/mecanismo.ax` reais; controle negativo |
| L6 | `benchmark_axia.py` | Tipo A: split \(20{,}16\)M/\(59{,}52\) fps vs passe único \(18{,}72\)M/\(64{,}10\) fps em 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, barreiras anteriores |

## Mecanismo

No núcleo Axia, `axia/testes/b0106_skinning_bones.ax` implementa as funções
reais de custo `passes_split`, `flop_split` e `flop_single`, decompondo o custo
por osso em \(16+12=28\) FLOP de matriz-vetor mais \(8\) FLOP de acumulação
ponderada. O programa varre \(K=1\ldots16\) contando passes (soma 40 no split
contra 16 no passe único) e determina exatamente \(K_{\max}=4\to8\) sob o
orçamento \(B_{60}=S/60=20\,000\,000\) FLOP/quadro. Calcula os fps de cada
modelo, a razão \(13/7\) em \(K=8\), o ganho \(14/13\) do passe único sobre o
split, os bytes trafegados (\(3{,}84\) MB contra \(1{,}92\) MB) e fixa os bits
f64 de dez valores. `src/mecanismo.ax` repete a varredura até \(K=32\),
confirma \(K_{\max}=4\) e \(8\), e verifica que \(20\,160\,000=14\cdot1\,440\,000\)
e \(18\,720\,000=13\cdot1\,440\,000\), provando a razão \(14/13\) direto nos
contadores inteiros.

### Classificação honesta

`VERIFIED_BROKEN`: o degrau de custo acima de 4 ossos é quebrado de frente
pelo passe único com paleta dinâmica: \(K=8\) volta a caber em 60 fps
(\(64{,}10\) fps) com custo linear \(13/7\) em vez de \(2\times\), e \(K_{\max}\)
dobra de 4 para 8. O custo de \(36\) FLOP/osso permanece e é respeitado; não há
violação de teto físico.
