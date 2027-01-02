# B-0116 — Limite de Profundidade de Pilha de Chamadas em Shaders de Compute Móveis

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Limite de Profundidade de Pilha de Chamadas em Shaders de Compute Móveis

### Natureza da afirmação

Shaders de compute móveis impõem uma pilha de chamadas de hardware pequena
(\(D_{\mathrm{hw}}=8\) frames por invocação). Uma cadeia recursiva de
profundidade 64 não compila ou estoura a pilha. A alternativa é uma pilha
explícita em memória local do workgroup: com \(L=32\,768\) B de memória local,
\(T=32\) invocações por workgroup e frame de \(F=4\) palavras \(\times 4\) B
\(=16\) B, a capacidade é

\[
D_{\max} = \left\lfloor \frac{L}{T\,F} \right\rfloor = 64\ \text{frames}
= 8\,D_{\mathrm{hw}}.
\]

A profundidade alvo \(D=64\) ocupa exatamente \(64\cdot16\cdot32=32\,768\) B;
\(D=65\) exigiria \(33\,280\) B (excede em 512 B). O trabalho da cadeia
\(S(D)=\sum_{k=1}^{D}k=D(D+1)/2\) é 2080 por invocação (66.560 adições para 32
invocações), contra \(S(8)=36\) sob a pilha de hardware. A barreira é superada
trocando a representação da recursão por um array de frames explícito em
memória local, com piso físico claro em 65 frames.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(D_{\mathrm{hw}}\) | profundidade da pilha de hardware (8) | \(\mathbb{Z}_{>0}\) | frame |
| \(D\) | profundidade alvo (64) | \(\mathbb{Z}_{>0}\) | frame |
| \(T\) | invocações por workgroup (32) | \(\mathbb{Z}_{>0}\) | invocação |
| \(F\) | bytes por frame (16 = 4 palavras × 4 B) | \(\mathbb{Z}_{>0}\) | B |
| \(L\) | memória local do workgroup (32768) | \(\mathbb{Z}_{>0}\) | B |
| \(D_{\max}\) | capacidade \(\lfloor L/(TF)\rfloor\) (64) | \(\mathbb{Z}_{>0}\) | frame |
| \(M(D)\) | memória total \(D\cdot T\cdot F\) | \(\mathbb{Z}_{>0}\) | B |
| \(S(D)\) | soma da cadeia \(D(D+1)/2\) | \(\mathbb{Z}_{>0}\) | adição |

### Hipóteses

- **H1:** cada frame da pilha explícita ocupa 4 palavras de 32 bits (16 B).
- **H2:** a memória local é particionada igualmente entre as 32 invocações do
  workgroup (1024 B por invocação no limite).
- **H3:** a pilha explícita é LIFO e o trabalho é a soma dos valores 1..D.
- **H4:** o hardware limita a pilha de chamadas a 8 frames por invocação,
  independente da memória local disponível.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmulas, unidades, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(D_{\max}=64\), \(S(64)=2080\), 32768 vs 33280, razão 8 |
| L3 | `verify_numeric.py` | mpmath 100 dps + intervalo + dupla via e bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 configs de threads/frames/memória/profundidade |
| L5 | `verify_axia.py` | `axia/testes/b0116_shader_stack.ax` + `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A determinístico: profundidade 8→64 (8×), 66560 adições |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0116_shader_stack.ax` implementa a função `soma_iterativa(n)`
com pilha explícita real: para cada frame empilha 4 palavras (valor + 3
palavras de estado) em uma lista Axia e depois desempilha somando os valores.
Para \(D=64\) a lista tem 256 palavras (1024 B por invocação), totalizando
32.768 B para 32 invocações. O teste afirma a capacidade 64, a razão 8× sobre
o hardware, a soma 2080, o total de 66.560 adições e as fronteiras 64/65.
`src/mecanismo.ax` repete a construção real da pilha de 256 palavras, confere
32768 B exatos e que 65 frames não cabem (33.280 > 32.768). Ambos usam o
compilador nativo Axia.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: substituir a pilha de chamadas de hardware por uma
pilha explícita iterativa em memória local eleva a profundidade de 8 para 64
frames (8×, 1024 B/invocação, 32 KB exatos no workgroup). Piso honesto: 65
frames exigem 33.280 B e não cabem em 32 KB; a capacidade é exatamente
\(\lfloor L/(TF)\rfloor\).
