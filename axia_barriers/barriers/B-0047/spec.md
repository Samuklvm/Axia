# B-0047 — Degradação de Emulação de Ray Tracing em Software Sem RT Cores

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Degradação de Emulação de Ray Tracing em Software Sem RT Cores

### Natureza da afirmação

Sem unidades RT dedicadas, o ray tracing é emulado por software. A cena determinística do teste tem \(B=256\) caixas AABB alinhadas em grade \(16\times 16\) (\(cx=2g_x-15\), \(cy=2g_y-15\), \(cz=10+2((7p)\bmod 5)\), meia-aresta \(0{,}9\)) e \(R=32\times 32=1024\) raios primários partindo da origem com direção \((t_x,t_y,10)\), \(t_{x,y}\in\{-15{,}5,-14{,}5,\ldots,15{,}5\}\).

O teste de interseção raio-AABB usa o método das lajes (*slab*): para cada eixo, \(t_{\min}=\max(t_{\min},\min(t_1,t_2))\), \(t_{\max}=\min(t_{\max},\max(t_1,t_2))\) com \(t_1=(\min-o)/d\), \(t_2=(\max-o)/d\); há acerto se \(t_{\max}\ge t_{\min}\), \(t_{\max}\ge0\), retornando \(\max(t_{\min},0)\).

A força bruta testa todas as caixas para todos os raios:

\[
T_{\text{bruto}} = R\,B = 1024\times 256 = 262144 \text{ testes}.
\]

O mecanismo constrói uma BVH balanceada bottom-up com \(32\) folhas de \(8\) primitivas: \(N_{\text{nós}}=2\cdot32-1=63\), raiz índice 62, e percorre em profundidade (filho esquerdo, depois direito) podando qualquer nó cuja entrada \(t_{\text{entrada}}\) seja negativa ou \(\ge\) melhor distância corrente. A BVH executa 32242 testes de AABB, reduzindo o custo em

\[
S = \frac{262144}{32242} = \frac{131072}{16121} \approx 8{,}130512995471745,
\]

com a mesma imagem: 732 raios acertam caixas e a distância mínima coincide bit a bit com a força bruta. A soma das distâncias mínimas (em ordem determinística, com soma compensada de Kahan) é \(819{,}5283104509207\), média \(1{,}119574194605083\). O `src/mecanismo.ax` usa cena menor (64 caixas em grade \(8\times 8\), 16 folhas de 4 primitivas, 31 nós, 256 raios): 16384 testes força bruta vs 4006 na BVH (ganho \(16384/4006\approx4{,}089865\)), 138 acertos e soma \(158{,}00492063492064\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(B\) | caixas AABB | \(256\) (teste), \(64\) (mec.) | caixa |
| \(R\) | raios primários | \(1024\) (teste), \(256\) (mec.) | raio |
| \(\text{bloco}\) | primitivas por folha | \(8\) (teste), \(4\) (mec.) | primitiva |
| \(N_{\text{nós}}\) | nós da BVH | \(63\) (teste), \(31\) (mec.) | nó |
| \(T_{\text{bruto}}\) | testes força bruta | \(262144\) (teste) | teste AABB |
| \(T_{\text{BVH}}\) | testes BVH | \(32242\) (teste) | teste AABB |
| \(S\) | redução de testes | \(131072/16121\) | — |
| \(\text{hits}\) | raios que acertam | \(732\) (teste), \(138\) (mec.) | raio |
| \(\Sigma t\) | soma de Kahan das distâncias | \(819{,}5283104509207\) | distância |
| \(\bar t\) | distância média | \(1{,}119574194605083\) | distância |

### Hipóteses

- **H1:** a cena é determinística e as caixas são AABB alinhadas aos eixos com meia-aresta 0,9 e centros inteiros ímpares em x/y e pares em z.
- **H2:** os 1024 raios partem da origem com \(d_z=10\) e \(d_{x,y}=t_{x,y}\).
- **H3:** a BVH agrupa 8 primitivas contíguas por folha e une os AABBs dos filhos; a poda usa \(t_{\text{entrada}}<0\) ou \(t_{\text{entrada}}\ge\text{melhor}\).
- **H4:** a força bruta e a BVH usam exatamente o mesmo teste slab, logo os valores de \(t\) devem coincidir bit a bit quando a poda é correta.
- **H5:** a soma das distâncias usa compensação de Kahan; a referência de 100 dígitos é a soma exata das interseções em precisão arbitrária.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, cena, teste slab, BVH, contagens e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3: 63 nós/raiz 62, 262144 testes, poda preserva mínimo, ordenação slab e ganho >8x |
| L3 | `verify_numeric.py` | mpmath 100 dps refazendo a cena e a BVH + `mpmath.iv` + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.500 casos aleatórios de slab + 200 mini-cenas BVH vs força bruta + fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0047_sw_raytrace.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 262144→32242 testes (8,13x), 732 hits, soma 819,5283 idêntica bit a bit |
| L7 | `verify_regression.py` | Regressão global do ledger e da suíte Axia |

## Mecanismo

`axia/testes/b0047_sw_raytrace.ax` constrói as 256 caixas em listas Axia, monta as 32 folhas e os 31 nós internos da BVH (raiz 62), dispara os 1024 raios determinísticos e calcula, para cada raio, o menor \(t\) por força bruta (262144 testes) e por travessia BVH recursiva com poda. A comparação bit a bit `best_v != best_b` deve ser falsa em todos os raios (0 divergências); a BVH executa 32242 testes e 732 raios acertam. A soma das distâncias dos acertos é feita com Kahan para reduzir o erro de acumulação, fixando os bits f64 de `speedup`, `soma_t` e `media_t`. O `src/mecanismo.ax` repete o mecanismo em cena 64/256 raios, com 31 nós, 4006 testes e 138 acertos.

Saída fixa do teste (`axia/testes/b0047_sw_raytrace.ax`):

```
BITS 4620766689966850591 4650419863072040631 4607720933098283987
RAYS 1024 256 262144 32242 732
AXIA-OK
```

Saída fixa do mecanismo (`src/mecanismo.ax`):

```
MECANISMO 4616290797277540064 4639763320483725801 16384 4006 138
B0047-MECANISMO-OK
```

### Classificação honesta

`VERIFIED_BROKEN`: a emulação por força bruta é quebrada pela BVH, que reduz os testes de AABB de 262144 para 32242 (8,13x) sem alterar a imagem. Isso não significa paridade com RT cores: a travessia continua sendo software em CPU e o ganho depende da cena, da qualidade da BVH e da coerência dos raios; o custo de construção da BVH e a largura de banda de memória não são contabilizados no modelo de contagem de testes. O ganho de 4,09x na cena do `mecanismo.ax` confirma a sensibilidade ao tamanho da cena/folha.
