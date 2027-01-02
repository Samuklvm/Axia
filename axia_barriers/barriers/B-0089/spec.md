# B-0089 — Layout Thrashing por Reflow e Repaint Síncrono em Árvores DOM

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Layout Thrashing por Reflow e Repaint Síncrono em Árvores DOM

### Natureza da afirmação

Quando um script alterna escrita de estilo e leitura de geometria
(`getBoundingClientRect`, `offsetHeight`) dentro do mesmo laço, cada leitura
força o navegador a recalcular layout e pintura sincronamente. Com árvore de
\(M\) nós, layout completo custa \(L=c_l M\); cada atualização tem custo de estilo
\(s\), pintura \(p\) e leitura \(r\). Para \(N\) atualizações intercaladas:

\[
T_{\text{thrash}} = N(L+s+p+r), \qquad
T_{\text{batch}} = N s + L + N p + N r,
\]

\[
T_{\text{thrash}} - T_{\text{batch}} = (N-1)L, \qquad
G = \frac{T_{\text{thrash}}}{T_{\text{batch}}}.
\]

No cenário \(M=1000\) nós, \(c_l=500\) ns/nó (\(L=500\,\mu\text{s}\)),
\(s=50\) ns, \(p=250\) ns, \(r=20\) ns e \(N=400\): \(T_{\text{thrash}}=200{,}128\) ms
e \(T_{\text{batch}}=0{,}628\) ms, ganho \(318{,}675\times\). O orçamento de quadro
é \(1000/60=16{,}6667\) ms; o padrão intercalado só comporta 33 atualizações por
quadro (34 estouram).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(M\) | nós da árvore DOM (1000) | \(\mathbb{N}_{>0}\) | nós |
| \(c_l\) | custo de layout por nó (500) | \(\mathbb{R}_{>0}\) | ns/nó |
| \(L=c_l M\) | custo de um reflow completo (500.000) | \(\mathbb{R}_{>0}\) | ns |
| \(N\) | elementos atualizados (400) | \(\mathbb{N}_{>0}\) | elementos |
| \(s,p,r\) | estilo, pintura e leitura (50, 250, 20) | \(\mathbb{R}_{\ge0}\) | ns |
| \(T_{\text{thrash}}\) | laço intercalado leitura/escrita | \(\mathbb{R}_{>0}\) | ns |
| \(T_{\text{batch}}\) | fases separadas com 1 reflow | \(\mathbb{R}_{>0}\) | ns |
| \(B_{60}\) | orçamento de quadro \(10^9/60\) | \(\mathbb{R}_{>0}\) | ns |

### Hipóteses

- **H1:** toda leitura de geometria após escrita suja invalida o layout e força
  um reflow síncrono completo de custo \(L\).
- **H2:** em fases separadas, \(N\) escritas de estilo coalescem em um único
  layout; as \(N\) leituras posteriores encontram a árvore limpa (custo \(r\)).
- **H3:** só a árvore inteira é percorrida no reflow; não há layout incremental
  escondido no baseline.
- **H4:** o procedimento é determinístico e os custos são lineares; reflows
  custam exatamente \(L\) cada.

### Cenas exatas

1. **Intercalado:** \(T_{\text{thrash}}=400\cdot500320=200.128.000\) ns = 200,128 ms.
2. **Em fases:** \(T_{\text{batch}}=400\cdot50+500000+400\cdot250+400\cdot20=628.000\) ns = 0,628 ms.
3. **Diferença:** \((N-1)L=399\cdot500000=199.500.000\) ns = 399 reflows evitados.
4. **Fronteira de quadro:** 33 iterações = 16.510.560 ns ≤ 16.666.666,7 ns;
   34 iterações = 17.010.880 ns > orçamento.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: diferença \((N-1)L\), ganho \(50032/157\), fronteira 33/34; Z3: monotonia e orçamento |
| L3 | `verify_numeric.py` | mpmath 100 dps, `mpmath.iv`, dupla via e bits f64 |
| L4 | `verify_adversarial.py` | ≥1.400 casos aleatórios e fronteiras \(N=1\), custos nulos, orçamento |
| L5 | `verify_axia.py` | `axia/testes/b0089_layout_thrash.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 200,128 ms → 0,628 ms (318,675×), 3 execuções idênticas |
| L7 | `verify_regression.py` | Regressão global e auditoria |

## Mecanismo

`axia/testes/b0089_layout_thrash.ax` implementa duas funções reais de contagem:
`time_thrash` (reflow completo dentro de cada iteração) e `time_batch`
(escritas em lote, um layout, pintura e leituras). O código calcula a diferença
exata \((N-1)L\), encontra por laço `enquanto` o máximo de 33 atualizações
intercaladas que cabe em 16,6667 ms e verifica que 34 estouram; fixa os bits f64
de todos os tempos. `src/mecanismo.ax` conta reflows (400 → 1) e confirma
\(T_{\text{thrash}}-T_{\text{batch}}=(N-1)L\) em nanossegundos inteiros. A
mudança de paradigma é de escalonamento: separar fases de leitura/escrita
(dirty-set + leitura após layout único), sem alegar layout incremental.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a representação de atualização muda de
escrita-leitura intercalada para fases separadas com dirty-set coalescido; o
ganho de 318,675× é exato nos contadores, mas um reflow completo de 0,5 ms por
lote continua existindo e é contabilizado.
