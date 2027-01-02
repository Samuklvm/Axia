# B-0039 — Saturação de CPU de Baixo IPC na Descompressão em Tempo Real (Zstd / LZ4 / Oodle Decode Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Saturação de CPU de Baixo IPC na Descompressão em Tempo Real (Zstd / LZ4 / Oodle Decode Wall)

### Natureza da afirmação

Em uma CPU fraca, a taxa de instruções é \(I=c\,f\,\text{IPC}\). Se cada byte
descomprimido custa \(k\) instruções e o alvo de payload em tempo real é \(R\),
o teto de decodificação e a ocupação da CPU são:

\[
I=c\,f\,\text{IPC},\qquad
T_{\text{dec}}=\frac{I}{k},\qquad
U=\frac{R\,k}{I}=\frac{R}{T_{\text{dec}}},\qquad
c_{\text{req}}=\frac{R\,k}{f\,\text{IPC}}=c\,U.
\]

O codec atende em tempo real se e somente se \(U\le1\) (ou \(T_{\text{dec}}\ge R\),
ou \(c_{\text{req}}\le c\)). O fluxo comprimido necessário é \(R_c=R/r\), onde \(r\)
é a razão de compressão; há um compromisso entre \(r\) e \(k\): codecs de razão
maior exigem mais instruções por byte.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(c\) | núcleos disponíveis | \(2\) | núcleos |
| \(f\) | frequência por núcleo | \(1{,}5\times10^9\) | Hz |
| \(\text{IPC}\) | instruções por ciclo (baixo IPC) | \(0{,}5\) | instr/ciclo |
| \(I=c\,f\,\text{IPC}\) | taxa de instruções | \(1{,}5\times10^9\) | instr/s |
| \(R\) | payload descomprimido em tempo real | \(900\times10^6\) | B/s |
| \(k\) | custo de decodificação | LZ4 0,8; Zstd 2,0; Oodle 2,5 | instr/B |
| \(r\) | razão de compressão | LZ4 2,1; Zstd 3,5; Oodle 3,0 | — |
| \(T_{\text{dec}}=I/k\) | teto de decodificação | \(\mathbb{R}_{>0}\) | B/s |
| \(U=Rk/I\) | utilização da CPU | \(\mathbb{R}_{\ge0}\) | — |
| \(c_{\text{req}}\) | núcleos exigidos | \(\mathbb{R}_{\ge0}\) | núcleos |
| \(R_c=R/r\) | banda comprimida necessária | \(\mathbb{R}_{>0}\) | B/s |

### Hipóteses

- **H1:** o custo de decodificação \(k\) é constante por byte descomprimido, sem
  aceleração SIMD/GPU dedicada e com IPC fixo em 0,5.
- **H2:** o alvo \(R=900\) MB/s de payload é sustentado e o escalonador usa até
  \(c=2\) núcleos a 1,5 GHz.
- **H3:** o custo de I/O do arquivo comprimido é apenas \(R_c=R/r\); a CPU é o
  recurso limitante modelado.
- **H4:** os três codecs têm \((k,r)\) fixos: LZ4 \((0{,}8,2{,}1)\), Zstd
  \((2{,}0,3{,}5)\), Oodle \((2{,}5,3{,}0)\); o seletor escolhe a maior razão
  entre os codecs que satisfazem \(T_{\text{dec}}\ge R\).

### Cena exata e camadas de verificação

\(I=2\cdot1{,}5\times10^9\cdot0{,}5=1{,}5\times10^9\) instr/s. Tetos:
LZ4 \(=1875\) MB/s, Zstd \(=750\) MB/s, Oodle \(=600\) MB/s. Utilizações:
LZ4 \(=0{,}48\) (passa; 0,96 núcleo), Zstd \(=1{,}2\) (falha; 2,4 núcleos),
Oodle \(=1{,}5\) (falha; 3,0 núcleos). Fluxos comprimidos:
LZ4 \(=900/2{,}1=428{,}5714\ldots\) MB/s, Zstd \(=900/3{,}5=257{,}1429\ldots\)
MB/s, Oodle \(=900/3{,}0=300\) MB/s. A 900 MB/s apenas LZ4 atende; baixando o
alvo para 500 MB/s, Zstd passa (750≥500) e é escolhido pela razão 3,5.

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, lei de decodificação, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(I,T_{\text{dec}},U,c_{\text{req}},R_c\) e condições de passe |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo e dupla via; bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos de núcleos/freq/IPC/custos/razões/alvos |
| L5 | `verify_axia.py` | `axia/testes/b0039_decode_wall.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 3 execuções idênticas e bits fixos vs mpmath |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0039_decode_wall.ax` percorre em Axia real as listas de custos e
razões, calcula \(I\), os três tetos, as utilizações e os fluxos comprimidos, e
afirma que apenas LZ4 passa em 900 MB/s. `src/mecanismo.ax` implementa o seletor
adaptativo de codec: em 900 MB/s escolhe LZ4 (razão 2,1); em 500 MB/s escolhe
Zstd (razão 3,5, pois 750≥500); em 1900 MB/s nenhum codec cabe e retorna 0,0.
O custo honesto é a troca de razão: para manter o payload de 900 MB/s com Zstd
seriam necessários 2,4 núcleos (ou mais IPC/frequência); o seletor não esconde
esse limite, apenas evita a saturação.

### Classificação honesta

`VERIFIED_BROKEN`: a saturação de CPU de baixo IPC é quebrada de frente para o
alvo de 900 MB/s escolhendo o codec que cabe no orçamento (LZ4, 48% da CPU),
com o trade-off de razão e o limite de núcleos de Zstd/Oodle declarados
explicitamente (120% e 150% da CPU no alvo original).
