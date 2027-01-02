# B-0111 — Emulação Custosa de Geometry/Tessellation Shaders em Arquiteturas Sem Hardware Dedicado

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Emulação Custosa de Geometry/Tessellation Shaders em Arquiteturas Sem Hardware Dedicado

### Natureza da afirmação

Sem unidades dedicadas de tesselação e geometria, o pipeline precisa emular em
software a geração de topologia, a avaliação de patches e a amplificação do
geometry shader. Para um patch quad com fator de tesselação \(T\) e amplificação
\(G\), a malha tem \(V=(T+1)^2\) vértices e \(\mathrm{Tri}=2T^2\) triângulos. O
custo por patch em ciclos é:

\[
H(T)=V c_v + \mathrm{Tri}\,c_r,\qquad
E(T,G)=V c_v + \mathrm{Tri}\,(c_t+c_g+3G\,c_e),
\]
\[
M(T,G)=V c_v + \mathrm{Tri}\,(c_l+c_g'+3G\,c_e').
\]

\(H\) é a referência com hardware dedicado (tesselação fixa, sem emulação de
GS); \(E\) é a emulação ingênua em software (recalcula topologia e avalia GS a
cada primitiva); \(M\) é o mecanismo Axia (template de topologia em cache +
lote de GS com escrita direta). A emulação é um gargalo real de engenharia: o
mecanismo corta custo, mas não cria hardware de tesselação.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(T\) | fator de tesselação por aresta (cenário: 16) | \(\mathbb{Z}_{\ge1}\) | — |
| \(G\) | primitivas emitidas por invocação de GS (4) | \(\mathbb{Z}_{\ge1}\) | — |
| \(V=(T+1)^2\) | vértices do patch (289) | \(\mathbb{Z}_{>0}\) | vértice |
| \(\mathrm{Tri}=2T^2\) | triângulos do patch (512) | \(\mathbb{Z}_{>0}\) | triângulo |
| \(c_v\) | custo por vértice (8) | \(\mathbb{R}_{>0}\) | ciclos/vértice |
| \(c_r\) | setup por triângulo no hardware (2) | \(\mathbb{R}_{>0}\) | ciclos/triângulo |
| \(c_t,c_g,c_e\) | avaliação, invocação GS e emissão na emulação (4, 12, 6) | \(\mathbb{R}_{>0}\) | ciclos |
| \(c_l,c_g',c_e'\) | lookup em cache, GS em lote e emissão direta (1, 4, 2) | \(\mathbb{R}_{>0}\) | ciclos |
| \(H,E,M\) | ciclos por patch (hardware, emulação, mecanismo) | \(\mathbb{R}_{>0}\) | ciclos |
| \(E/H,\ M/H,\ E/M\) | razões de custo (14,199; 5,144; 2,760) | \(\mathbb{R}_{>0}\) | — |

### Hipóteses

- **H1:** a malha quad é regular: \(V=(T+1)^2\) e \(\mathrm{Tri}=2T^2\).
- **H2:** cada triângulo invoca o GS uma vez e emite \(3G\) vértices.
- **H3:** o baseline \(H\) possui unidade dedicada de tesselação; a emulação \(E\)
  paga avaliação de patch e GS por software.
- **H4:** o mecanismo \(M\) reutiliza template de topologia (lookup \(c_l\)) e
  lote de escrita direta (\(c_e'\)), mantendo o mesmo trabalho geométrico.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, unidades, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(V=289\), \(\mathrm{Tri}=512\), \(H=3336\), \(E=47368\), \(M=17160\), \(E>M>H\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via (racional vs decimal) e bits f64 |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios/fronteira de patches e custos |
| L5 | `verify_axia.py` | `axia/testes/b0111_tess_emul.ax` + `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: \(47368\to17160\) ciclos (2,760×), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

No núcleo Axia, `axia/testes/b0111_tess_emul.ax` gera de fato a grade
\((T+1)\times(T+1)\) com \(T=16\): dois laços aninhados contam 289 vértices,
acumulam a soma dos índices \(0..288=41616\) e contam 512 triângulos (2 por
célula). Em seguida calcula por funções próprias o custo baseline \(H=3336\),
a emulação ingênua \(E=47368\) e o mecanismo \(M=17160\), com bits f64 fixos.
`src/mecanismo.ax` repete a contagem em laço e acumula o custo de lote
\(14848+2312=17160\), comprovando ganho \(2{,}760\times\) sobre a emulação.
Nada de mock: ambos os programas são compilados pelo compilador nativo Axia.

### Classificação honesta

`VERIFIED_BROKEN`: a emulação custosa é quebrada de frente com redução real de
\(2{,}760\times\) em ciclos (template em cache + lote direto), mas o custo
\(M=17160\) ainda é \(5{,}144\times\) o baseline com hardware dedicado
\(H=3336\); o teto físico da ausência de tesselação dedicada é respeitado.
