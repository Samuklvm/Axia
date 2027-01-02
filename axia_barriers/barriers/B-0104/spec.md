# B-0104 — Sangramento de Bordas em Filtragem Bilinear de Texture Atlases (Texture Bleeding)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Sangramento de Bordas em Filtragem Bilinear de Texture Atlases (Texture Bleeding)

### Natureza da afirmação

Um atlas empacota \(C\times R\) telas de \(S\times S\) texels numa única textura.
Para uma tela sem margem (gutter \(G=0\)), a amostra bilinear no centro do último
texel da tela \((x,y)=(S-\tfrac12,S-\tfrac12)\) usa os taps
\(\lfloor x\rfloor,\lfloor x\rfloor+1\): o segundo tap tem índice \(S\), que já
pertence à tela vizinha do atlas — sangramento de borda (*texture bleeding*).
A fração de amostras sangradas em 2D é

\[
f_{\text{bleed}}(S) = 1 - \left(\frac{S-1}{S}\right)^2 = \frac{2S-1}{S^2}.
\]

Inserindo um gutter de \(G\) texels em cada lado da tela, o passo da célula vira
\(P = S + 2G\). O maior índice de tap para amostras em centros de texel é
\(G + (S-1) + 1 = G+S\), enquanto a célula ocupa \(0\ldots S+2G-1\); logo o
sangramento entre telas é eliminado se e somente se \(G \ge 1\). O custo é
exatamente geométrico:

\[
\frac{A_{\text{padded}}}{A_{\text{base}}} = \left(\frac{S+2G}{S}\right)^2 = 1 + \frac{4G(S+G)}{S^2}.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | lado da tela em texels (cenário: 16) | \(\mathbb{N}_{\ge2}\) | texels |
| \(C, R\) | colunas e linhas de telas no atlas (cenário: \(4\times4\)) | \(\mathbb{N}_{\ge1}\) | — |
| \(G\) | gutter por lado da tela (cenário: 0 baseline, 1 mecanismo) | \(\mathbb{N}_{\ge0}\) | texels |
| \(P=S+2G\) | passo da célula no atlas | \(\mathbb{N}\) | texels |
| \(f_{\text{bleed}}\) | fração de amostras bilineares que cruzam a tela | \([0,1]\) | — |
| \(A\) | texels/bytes totais do atlas (RGBA8: 4 B/texel) | \(\mathbb{N}\) | texels/B |
| \(x,y\) | coordenada local de amostra em unidades de texel | \([0,S]\) | texels |

### Cenas exatas

1. **Baseline (`G=0`, `S=16`, atlas \(4\times4\)):** atlas \(64\times64=4096\)
   texels, \(16384\) B RGBA8. Amostras de centros de texel: \(16\cdot256=4096\);
   sangram \(16\cdot(2S-1)=16\cdot31=496\); \(f_{\text{bleed}}=31/256=0{,}12109375\).
2. **Mecanismo (`G=1`):** \(P=18\), atlas \(72\times72=5184\) texels,
   \(20736\) B. O tap máximo é \(17 = P-1\), dentro da célula; sangramento entre
   telas \(=0\). O gutter absorve exatamente as mesmas 496 amostras de borda.
3. **Custo:** razão \(5184/4096=81/64=1{,}265625\); overhead \(17/64=0{,}265625\);
   \(68\) texels extras por célula, \(4352\) B extras no atlas \(4\times4\).

### Hipóteses

- **H1 (bilinear padrão):** a filtragem usa os 4 texels vizinhos com pesos
  \(\lfloor x\rfloor,\lfloor x\rfloor+1\) e interpolação linear por eixo.
- **H2 (amostragem em centros de texel):** o conjunto de amostras é a grade
  regular de centros de texel da tela, que reproduz exatamente a medida contínua
  da faixa de largura 1 texel por eixo.
- **H3 (gutter preenchido):** o gutter \(G\ge1\) recebe cor de borda/clamp, de
  modo que o filtro nunca mistura com a tela vizinha.
- **H4 (atlas RGBA8):** 4 bytes por texel; sem mipmaps nem compressão.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(1-((S-1)/S)^2=(2S-1)/S^2\), folga do tap \(G-1\), overhead \(4G(S+G)/S^2\); Z3: gutter mínimo inteiro \(G=1\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via (contagem vs forma fechada, Fraction) + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: parâmetros aleatórios, varredura discreta exata, fronteiras \(S=2..4096\), gutter negativo |
| L5 | `verify_axia.py` | `axia/testes/b0104_texture_bleed.ax` e `src/mecanismo.ax` compilados/executados; controle negativo |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 496/4096 sangram → 0; custo 81/64 em 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, barreiras anteriores |

## Mecanismo

No núcleo Axia, `axia/testes/b0104_texture_bleed.ax` percorre de fato as 16
telas e os 256 centros de texel de cada uma (4096 amostras), calculando por
`inteiro(f64(i)+0.5)` os taps bilineares de cada amostra. Sem gutter, conta
exatamente 496 amostras com tap fora da tela (16 telas × 31); com \(G=1\),
conta 0 sangramentos entre telas e 496 amostras absorvidas pelo gutter. O
programa calcula ainda a razão de memória \(81/64=1{,}265625\), o overhead
\(17/64\), e fixa os bits f64 de todos os valores. `src/mecanismo.ax` simula a
amostra de borda \(x=15{,}75\): com \(G=0\) os taps \(15\) e \(16\) pertencem a
células diferentes (tela 0 e tela 1); com \(G=1\) os taps \(16\) e \(17\) ficam
ambos na mesma célula \(0\ldots17\), com o tap extremo \(17\) no gutter. A
varredura completa de uma tela confirma zero taps fora da célula.

### Classificação honesta

`VERIFIED_BROKEN`: o sangramento é eliminado de frente por padding de 1 texel,
com custo de memória medido e exato (\(81/64\) do atlas, \(+26{,}5625\%\)). O
gutter ocupa memória real; a barreira é de engenharia de empacotamento, não uma
lei física.
