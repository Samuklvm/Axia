# B-0107 — Quebra de Instancing por Divergência de Materiais e Estados de Pipeline

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Quebra de Instancing por Divergência de Materiais e Estados de Pipeline

### Natureza da afirmação

Instancing agrupa desenhos que compartilham o mesmo estado de pipeline. Se as
\(N\) instâncias chegam ao driver com materiais alternados — aqui a sequência
cíclica \(m_i = i \bmod M\) com \(M\) materiais — cada instância forma um run
próprio de tamanho 1: são \(R=N\) chamadas de desenho e \(R-1\) trocas de
estado. Se cada draw custa \(c_d\) e cada troca de pipeline custa \(c_s\), o
tempo de CPU por quadro é

\[
C(R) = R\,c_d + (R-1)\,c_s = (c_d+c_s)R - c_s.
\]

Ordenar as instâncias por material (counting sort em \(M\) grupos contíguos)
reduz os runs a \(R=M\), preservando as \(N\) instâncias. O custo marginal de
um draw adicional é \(c_d+c_s>0\), de modo que a ordenação nunca piora o
custo e reduz o número de draws por um fator \(N/M\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | instâncias por quadro (cenário: 2000) | \(\mathbb{N}_{\ge1}\) | instâncias |
| \(M\) | materiais/variantes de pipeline (cenário: 8) | \(\mathbb{N}_{\ge1}\) | materiais |
| \(R\) | runs (draw calls) na sequência | \(\mathbb{N}_{\ge1}\) | draws |
| \(c_d\) | custo por draw call (cenário: 20) | \(\mathbb{R}_{>0}\) | µs |
| \(c_s\) | custo por troca de estado (cenário: 10) | \(\mathbb{R}_{>0}\) | µs |
| \(C(R)\) | custo de CPU por quadro | \(\mathbb{R}_{>0}\) | µs |
| \(B_{60}\) | orçamento a 60 fps \(=10^6/60\) | \(\mathbb{R}_{>0}\) | µs/quadro |

### Cenas exatas

1. **Baseline sem ordenação (\(R=2000\)):** \(C=2000\cdot20+1999\cdot10=59\,990\) µs
   \(=59{,}99\) ms; \(C\cdot60=3\,599\,400>10^6\): excede o orçamento de 60 fps
   em \(2{,}6\times\); o teto de CPU é \(10^6/59\,990=100\,000/5999\approx16{,}669\) fps.
   Lote médio \(=1\) instância por draw.
2. **Mecanismo ordenado por material (\(R=8\)):** \(C=8\cdot20+7\cdot10=230\) µs
   \(=0{,}23\) ms; \(C\cdot60=13\,800\le10^6\); teto de CPU
   \(=10^6/230=100\,000/23\approx4347{,}83\) fps; folga
   \(=1000/60-0{,}23=4931/300\approx16{,}4367\) ms; lote médio \(=2000/8=250\).
3. **Ganhos:** tempo \(59\,990/230=5999/23\approx260{,}826\times\); draw calls
   \(2000/8=250\times\); trocas de estado \(1999\to7\).
4. **Fronteira de orçamento:** \((30R-10)\cdot60\le10^6\iff R\le5003/9\approx555{,}89\),
   logo \(R_{\max}=555\) (\(C(555)\cdot60=998\,400\); \(C(556)\cdot60=1\,000\,200\)).

### Hipóteses

- **H1 (driver single-threaded):** o custo de CPU é dominado por draws e
  trocas de estado, sem sobreposição paralela que esconda o gargalo.
- **H2 (custo constante por operação):** \(c_d=20\) µs e \(c_s=10\) µs não
  dependem do material; o pipeline é recompilado apenas na troca.
- **H3 (sequência cíclica):** sem ordenação, \(m_i=i\bmod 8\) alterna a cada
  instância, gerando exatamente \(R=N\) runs.
- **H4 (ordenação barata):** contar/agrupar 2000 instâncias em 8 baldes custa
  \(O(N+M)\) e é desprezível frente a \(59{,}99\) ms.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses, unidades e mecanismo |
| L2 | `verify_symbolic.py` | SymPy: \(C(R)=(c_d+c_s)R-c_s\), diferenças, \(C(2000)=59990\), \(C(8)=230\), \(5999/23\), \(R_{\max}=5003/9\), folga \(4931/300\); Z3: monotonia, fronteira 555/556, razões |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 sequências aleatórias: contagem exata de runs, ordenação, custo, fronteira de orçamento, sequências cíclicas |
| L5 | `verify_axia.py` | `axia/testes/b0107_instancing_divergence.ax` e `src/mecanismo.ax` reais; controle negativo |
| L6 | `benchmark_axia.py` | Tipo A: 2000 draws/59,99 ms → 8 draws/0,23 ms em 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, barreiras anteriores |

## Mecanismo

`axia/testes/b0107_instancing_divergence.ax` modela a sequência cíclica
`i % 8`, conta os runs por transição de material (2000 runs, 1 instância por
draw) e executa a ordenação real por material: para cada um dos 8 materiais
varre as 2000 instâncias e forma lotes contíguos, totalizando 8 grupos de
exatamente 250 instâncias. Avalia `custo_us(R)=30R-10` em µs, confirma
\(59\,990\) µs contra \(230\) µs, a razão \(5999/23\), a redução de 250x nos
draws, fps de CPU, lote médio e folga de 16,44 ms, além de verificar
monotonicidade para \(R=1\ldots32\) e o orçamento sem arredondamento
(\(C\cdot60\le10^6\)). `src/mecanismo.ax` constrói explicitamente as listas
`seq_orig` e `seq_ord` com `lista_adicionar`, conta runs reais em ambas
(2000 contra 8) e fixa os bits f64 dos custos e razões.

### Classificação honesta

`VERIFIED_BROKEN`: a quebra de instancing por divergência de materiais é
resolvida de frente com ordenação por material (counting sort), derrubando o
custo de CPU de \(59{,}99\) ms para \(0{,}23\) ms — \(260{,}826\times\) — e
recolocando o quadro com folga dentro de 60 fps. O custo honesto é manter um
índice/ordenação por material e aceitar \(M\) trocas de pipeline por quadro;
não há violação de nenhum teto físico, apenas reorganização de submissão.
