# EXP-088 · O que muda na leitura quando uma região muda?

**Axia Core 0.7.0-dev** · [Hipóteses](hipotese.md) · [Resultados e limites](conclusao.md) · [Guia](../../axia/matematica/README.md#leituras-ponderadas)

Uma loja compara as vendas de duas colunas de setores. Ao somar dez unidades a todos os setores, o total vendido cresce, mas a diferença entre as duas colunas fica igual. A [demonstração em Axia](../../axia/matematica/projecoes.ax) calcula a sequência completa de diferenças. O problema aqui é descobrir o efeito de cada ajuste sem percorrer a loja inteira a cada vez.

## Da grade para a leitura

Sejam $G_t$ a grade após $t$ operações, $P$ a grade de pesos fixos e $S_t=\sum_i P_i G_{t,i}$. Cada ajuste acrescenta um inteiro $\delta_t$ a um retângulo $R_t$. Distribuindo a soma sobre o ajuste, obtemos

$$
S_t = S_{t-1} + \delta_t \sum_{i \in R_t} P_i .
$$

O [Core](../../axia/rt/projecoes.ax) começa com o produto interno da grade original e dos pesos. Um mapa guarda a soma dos pesos desde a origem até cada célula, inclusive. Escreva $F(x,y)$ para a soma no retângulo $[0,x)\times[0,y)$. Se um limite é zero, $F$ vale zero. Caso contrário, a soma fica na célula $(x-1,y-1)$ do mapa. Para $R=[x,a)\times[y,b)$, basta consultar

$$
\sum_{i\in R}P_i = F(a,b)-F(x,b)-F(a,y)+F(x,y).
$$

A identidade se mantém com sobreposição, sinais mistos e aritmética módulo $2^{64}$. O programa escreve cada leitura, inclusive quando o ajuste não tem efeito. Depois aplica o lote à grade usando o [seletor de planos do EXP-087](../EXP-087-incidencia/README.md).

Para $n$ células e $m$ regiões, preparar os pesos e a soma inicial custa $O(n)$. A sequência custa $O(m)$. A grade final também custa $O(n+m)$ porque o plano XY usa menos de $4n$ escritas de transformação e até $4m$ nos cantos. O seletor escolhe um custo de escrita igual ou menor. As saídas auxiliares ocupam $n+m+1$ inteiros. No ensaio são **106.504 bytes** de elementos, sem os cabeçalhos das listas.

## Dois ensaios distintos

1. **O que melhora ao recompilar?** Usamos exatamente os fontes da bancada 0.6 nas duas compilações. A [emissão nativa](../../axia/alvo.ax) usa SSE2 em x64 e Advanced SIMD em ARM64. Em faixas contíguas, soma dois inteiros por vez. Em prefixos de passo unitário guarda a soma em um registrador. Para passos maiores processa pares independentes. Diferenças percorrem o eixo em sentido inverso. Cada laço trata o elemento ímpar que sobrar. O [planejamento](../../axia/rt/incidencia.ax) reconhece lotes de altura 1, nos quais diferenciar em Y nunca reduz o número de escritas.
2. **Qual é o ganho de acompanhar uma leitura?** A [nova bancada](../../axia/matematica/bancada_leituras.ax) compara três métodos na mesma versão. A releitura agrupa as operações, atualiza a grade e calcula um produto interno após cada grupo. O controle manual usa a mesma identidade incremental com `zeta_em`, acessos às listas e adições em Axia. A função `projetar_em` recebe duas listas reutilizáveis. Os três métodos entregam a grade final. Os dois incrementais geram o histórico completo, inclusive quando a comparação exige só algumas leituras.

## Como reproduzir

Na raiz do repositório em Linux x64, use um diretório novo para os executáveis e relatórios. A primeira parte compara A e B. O cabeçalho de ambos mostra 0.6 porque o texto vem do programa de entrada. O último comando mede a nova seção `[leituras]`.

```sh
set -eu
d=$(mktemp -d)
base=38dd767fcc241cb86d41da59de3a01ffea3da183
git archive "$base" axia | tar -x -C "$d"
ax="$PWD/axia/bin/linux-x64/axia"
src="$d/axia/matematica/bancada.ax"
"$d/axia/bin/linux-x64/axia" build "$src" -o "$d/A"
"$ax" build "$src" -o "$d/B"
cmp "$d/A" "$d/axia/bin/linux-x64/bancada"
for id in A1 B1 B2 A2
do
    mkdir "$d/$id"
    (cd "$d/$id" && "$d/$(printf %.1s "$id")")
done
"$ax" build experimentos/EXP-088-projecoes/src/conferir_faixas.ax -o "$d/faixas"
"$d/faixas"
"$ax" build axia/testes/leituras.ax -o "$d/leituras"
"$d/leituras"
"$ax" build axia/matematica/bancada.ax -o "$d/serie"
for id in 1 2 3
do
    mkdir "$d/$id"
    (cd "$d/$id" && "$d/serie")
done
```

O [controle das faixas](src/conferir_faixas.ax) usa uma fórmula fechada para conferir 771 grades com larguras de 1 a 257. O [controle por célula](../../axia/testes/leituras.ax) refaz cada prefixo de operações e confere também o mapa, as entradas, o plano e a reutilização das saídas. Para testar só a bancada no Windows, siga o [guia da distribuição](../../axia/README.md#bancada-portátil).
