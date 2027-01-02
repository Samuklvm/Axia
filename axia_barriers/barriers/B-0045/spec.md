# B-0045 — Tradeoff Tamanho de Grupo vs Overhead de Metadados de Escala em Quantização Sub-4-Bit

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Tradeoff Tamanho de Grupo vs Overhead de Metadados de Escala em Quantização Sub-4-Bit

### Natureza da afirmação

Considere \\(n=512\\) pesos quantizados em 2 bits (4 níveis uniformes
\\(\\{-1{,}5,-0{,}5,0{,}5,1{,}5\\}\\)). Cada grupo de tamanho \\(g\\) tem escala
bruta \\(s_k = \\max_{i\\in g_k}|w_i| / 1{,}5\\). O baseline armazena uma escala
f64 (64 bits) por grupo, enquanto a dupla quantização armazena uma escala
mestre f64 única para o vetor (64 bits no total) e um código de 8 bits por
escala de grupo:

\\[
b_{\\text{base}}(g) = 2 + \\frac{64}{g},\\qquad
b_{\\text{dqt}}(g) = 2 + \\frac{64}{n} + \\frac{8}{g}.
\\]

Com orçamento fixo \\(B = 3{,}125 = 25/8\\) bits/peso:

- **baseline:** \\(b_{\\text{base}}(64)=3{,}0\\le B\\) e
  \\(b_{\\text{base}}(128)=2{,}5\\le B\\); \\(g=32\\) já custa 4,0 e não cabe.
  O menor MSE entre os viáveis é obtido em \\(g=64\\).
- **dupla quantização:** \\(b_{\\text{dqt}}(g)=2+1/8+8/g\\le 25/8\\) exige
  \\(g\\ge 8\\); em \\(g=8\\) a cota é atingida exatamente,
  \\(b_{\\text{dqt}}(8)=25/8=3{,}125\\). O menor MSE é obtido em \\(g=8\\).
- Reduzir o grupo de 64 para 8 dá 8 vezes mais escalas para o mesmo custo de
  metadados; no vetor determinístico do teste,
  \\(\\mathrm{MSE}_{\\text{base}}(64)=0{,}05342771742078989\\),
  \\(\\mathrm{MSE}_{\\text{dqt}}(8)=0{,}026660163690688493\\), razão
  \\(\\approx 2{,}0040281087790324\\).

A escala dupla é \\(\\hat s = s_{\\max}\\,\\mathrm{code}/255\\), com
\\(\\mathrm{code} = \\mathrm{clamp}(\\lfloor 255\\,s/s_{\\max}+1/2\\rfloor,1,255)\\).
O level de 2 bits é escolhido por arredondamento de \\(w/\\hat s + 1{,}5\\)
para \\(\\{0,1,2,3\\}\\) e reconstruído como \\((k-1{,}5)\\hat s\\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \\(n\\) | número de pesos | \\(512\\) | peso |
| \\(g\\) | tamanho do grupo | \\(4,8,16,32,64,128\\) | peso |
| \\(w_i\\) | peso determinístico | \\(\\approx[-1{,}234,1{,}234]\\) | valor |
| \\(s_k\\) | escala bruta do grupo | \\(>0\\) | valor |
| \\(s_{\\max}\\) | maior escala bruta | \\(>0\\) | valor |
| \\(\\mathrm{code}\\) | código de 8 bits da escala | \\([1,255]\\cap\\mathbb{Z}\\) | código |
| \\(B\\) | orçamento de taxa | \\(25/8=3{,}125\\) | bit/peso |
| \\(b_{\\text{base}}\\) | taxa baseline | \\(2+64/g\\) | bit/peso |
| \\(b_{\\text{dqt}}\\) | taxa com dupla quantização | \\(2+64/n+8/g\\) | bit/peso |
| \\(\\mathrm{MSE}\\) | erro quadrático médio | \\(\\ge 0\\) | valor² |

### Hipóteses

- **H1:** pesos de 2 bits usam 4 níveis uniformes; o custo de índice é sempre 2 bits/peso.
- **H2:** \\(w_i = (i\\bmod 64 - 31{,}5)/32 + 0{,}25\\,((7i\\bmod 11)-5)/5\\) no teste determinístico.
- **H3:** a escala de grupo é \\(\\max|w|/1{,}5\\); a dupla quantização usa escala mestre f64 única e código de 8 bits por grupo.
- **H4:** o critério de seleção entre grupos viáveis é o menor MSE; o orçamento é \\(3{,}125\\) bpe.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas de bpe, quantizador e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3: limiares de viabilidade, bpe 3,0 vs 3,125, MSE exato e razão > 2 |
| L3 | `verify_numeric.py` | mpmath 100 dps + Fraction exato + `mpmath.iv` + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.200 casos aleatórios de escalas/quantização + seleção determinística |
| L5 | `verify_axia.py` | `axia/testes/b0045_group_quant.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: g=64 (3,0 bpe) → g=8 (3,125 bpe), MSE razão 2,004x |
| L7 | `verify_regression.py` | Regressão global do ledger e da suíte Axia |

## Mecanismo

`axia/testes/b0045_group_quant.ax` gera os 512 pesos determinísticos, implementa
`mse_quant(w,g,dqt)` com escalas por grupo, dupla quantização de 8 bits e
clamp dos níveis 0..3, e avalia os seis grupos \\(g\\in\\{4,8,16,32,64,128\\}\\).
O baseline viável escolhe \\(g=64\\) (3,0 bpe, MSE `0.05342771742078989`); a
dupla quantização escolhe \\(g=8\\) (3,125 bpe, MSE `0.026660163690688493`) e
reduz o MSE em `2.0040281087790324x`. O `src/mecanismo.ax` fixa os mesmos
MSEs/razão no mesmo orçamento e imprime a comparação g=64 vs g=8.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: em vez de apenas ajustar \\(g\\) com escalas f64
completas, o formato muda para uma escala mestre f64 + códigos de 8 bits por
grupo, alocando o orçamento de metadados de forma diferente e viabilizando
\\(g=8\\) em 3,125 bpe. O ganho de MSE é de 2,004x no vetor sintético do teste
(apenas 0,4% acima de 2x) e depende da distribuição dos pesos e da quantização
de 8 bits das escalas; o baseline também tem \\(g=128\\) viável, porém com MSE
maior. A memória total de índices + metadados permanece dentro do mesmo
orçamento declarado.
