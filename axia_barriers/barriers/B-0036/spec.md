# B-0036 — Lei de Zipf no Carregamento de Especialistas MoE (Long-Tail Disk I/O Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Lei de Zipf no Carregamento de Especialistas MoE (Long-Tail Disk I/O Wall)

### Natureza da afirmação

Em um MoE com \(E\) especialistas, a frequência de roteamento segue Zipf de
expoente \(s=1\): o especialista de posto \(r\) tem probabilidade

\[
p_r=\frac{1/r}{H_E},\qquad H_n=\sum_{r=1}^{n}\frac{1}{r}.
\]

Um cache que retém os \(k\) especialistas mais quentes cobre
\(C_k=H_k/H_E\) dos despachos; a cauda \(q_k=1-C_k\) continua gerando faltas.
Para \(T\) despachos independentes e especialistas de \(S_e\) bytes:

\[
F_k=T\,q_k,\qquad B_k=F_k S_e,\qquad
D_{\text{esp}}(T)=\sum_{r=1}^{E}\left(1-(1-p_r)^T\right).
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(E\) | número de especialistas | \(64\) | especialistas |
| \(k\) | especialistas quentes em cache | \(\{8,16,32\}\) | especialistas |
| \(T\) | número de despachos | \(1024\) | despachos |
| \(S_e\) | tamanho de um especialista | \(67\,108\,864\) (64 MiB) | B |
| \(p_r\) | probabilidade Zipf do posto \(r\) | \((0,1]\) | — |
| \(H_n\) | número harmônico generalizado (\(s=1\)) | \(\mathbb{R}_{>0}\) | — |
| \(C_k=H_k/H_E\) | cobertura do top-\(k\) | \([0,1]\) | — |
| \(F_k=T(1-C_k)\) | faltas esperadas na cauda | \(\mathbb{R}_{\ge0}\) | faltas |
| \(B_k=F_kS_e\) | bytes de disco da cauda | \(\mathbb{R}_{\ge0}\) | B |
| \(D_{\text{esp}}\) | especialistas distintos esperados | \([1,E]\) | especialistas |

### Hipóteses

- **H1:** o roteamento é estacionário e segue Zipf \(s=1\) com postos
  \(1,\ldots,E\); os \(T\) despachos são independentes.
- **H2:** todos os especialistas têm o mesmo tamanho \(S_e=64\) MiB e uma falta
  carrega o especialista inteiro.
- **H3:** o cache é apenas a lista top-\(k\) (sem cache de cauda) e consultas
  repetidas ao mesmo especialista da cauda não são agrupadas no modelo base.
- **H4:** o custo de disco é proporcional aos bytes lidos; não há prefetch nem
  compressão.

### Cena exata e camadas de verificação

Para \(E=64\): \(H_{64}=4{,}743890903705769\ldots\),
\(H_8=2{,}717857142857143\ldots\), \(C_8=0{,}5729172946903234\ldots\),
\(q_8=0{,}4270827053096766\ldots\). Com \(T=1024\):
\(F_8=437{,}3326902371088\ldots\) faltas e
\(B_8=29\,348\,900\,031{,}876\ldots\) B (≈29,35 GB), contra
\(64\cdot64\) MiB \(=4\,294\,967\,296\) B (4 GiB) de uma única passada completa:
razão \(6{,}8333\times\). A ocupação esperada é \(D_{\text{esp}}=63{,}5536\)
especialistas distintos. Maior \(k\) ajuda, mas não zera a cauda:
\(C_{16}=0{,}7126489757\), \(F_{16}=294{,}2474\); \(C_{32}=0{,}8555203477\),
\(F_{32}=147{,}9472\).

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, lei de Zipf, ocupação, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(p_r\), soma=1, monotonicidade, cobertura e cauda |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo e dupla via; bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos de Zipf \(s\), \(E\), \(k\), \(T\) e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0036_zipf_moe.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 3 execuções idênticas e bits fixos vs mpmath |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0036_zipf_moe.ax` calcula em Axia real \(H_{64}\) e \(H_8\) por
laço, a cobertura, a cauda, as faltas e os bytes, verifica a monotonicidade das
probabilidades e calcula a ocupação esperada \(D_{\text{esp}}\) por multiplicação
repetida de \(1-p_r\) em 1024 passos. `src/mecanismo.ax` varre \(k=8,16,32\):
a admissão top-\(k\) reduz as faltas de 437,33 para 294,25 e 147,95, mas a cauda
restante ainda paga \(147{,}95\cdot64\) MiB por 1024 despachos. A política
honesta é top-\(k\) mais agrupamento temporal da cauda (ou manter todos os 4 GiB
residentes, quando a RAM permite): nenhum cache finito elimina a cauda longa.

### Classificação honesta

`VERIFIED_BROKEN`: a parede ingênua de I/O da cauda é quebrada de frente para o
conjunto quente (top-8 cobre 57,29% e evita 586,67 cargas em 1024), mas a cauda
longa continua sendo um custo real de disco; a classificação registra o ganho
e o limite remanescente sem alegar desaparecimento da cauda.
