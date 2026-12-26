# EXP-087 · Atualizar uma grade pelas bordas

**Axia Core 0.6.0-dev** · [Hipóteses](hipotese.md) · [Resultados](conclusao.md) · [Como programar](../../axia/matematica/README.md#grades-e-subconjuntos)

Considere um mapa de ocupação. Mil regiões recebem acréscimos ou descontos e precisamos da contagem final em cada célula. Se as regiões se sobrepõem, percorrer o interior de cada uma repete parte do trabalho. Uma alternativa é representar as mudanças pelas bordas. A vantagem depende da forma dos retângulos e do custo de transformar a grade original.

## Transformada e inversa

Em uma linha, a soma acumulada $Z$ e a diferença $M$ obedecem a

$$
(Zv)_i = \sum_{j=0}^{i} v_j, \qquad (Mu)_i=u_i-u_{i-1}, \quad u_{-1}=0.
$$

Os termos consecutivos se cancelam em $MZ$ e $ZM$. O mesmo vale módulo $2^{64}$, que é a aritmética inteira do Core. Na [implementação](../../axia/rt/incidencia.ax), as somas percorrem índices crescentes. A diferença percorre índices decrescentes para ler o vizinho original antes de substituí-lo.

Num produto de cadeias, a ordem compara cada coordenada. Somar os predecessores em um eixo de cada vez produz a soma sobre todos os predecessores. Os eixos distintos comutam, pois os somatórios finitos podem trocar de ordem. Assim, as diferenças por eixo implementam a inversão de Möbius. Para $N$ elementos e eixos de tamanhos $n_j$, a transformação faz $\sum_j (N-N/n_j)$ escritas e usa espaço de trabalho constante, além dos dados e dimensões. Quando todos os lados valem dois, os predecessores são os subconjuntos de cada máscara. Para $d$ bits são $d 2^{d-1}$ somas em uma lista com $2^d$ elementos.

## Escolha entre quatro planos

A diferença de uma faixa vale +1 no início, −1 no fim exclusivo se ele ainda pertencer ao domínio e zero nos demais pontos. Em duas dimensões, multiplicar os dois indicadores de faixa dá o indicador de um retângulo. Aplicar diferenças nos dois eixos deixa até quatro cantos, com sinais alternados. A linearidade permite transformar a grade inicial uma vez, aplicar todos os acréscimos e só então reconstruir os valores.

Para largura $W$ e altura $H$, defina $C_x=2(W-1)H$ e $C_y=2(H-1)W$. Cada custo inclui a diferença inicial e a soma final. Em cada retângulo não vazio com incremento não nulo, $a$ e $b$ são a largura e a altura. O número $e_x$ vale 1 se a faixa termina na borda direita e 2 nos demais casos. A regra análoga na borda inferior define $e_y$.

| Código | Representação | Escritas nos elementos da grade |
|---|---|---|
| 0 | Valores originais | $\sum ab$ |
| 1 | Diferenças em X | $C_x+\sum e_x b$ |
| 2 | Diferenças em Y | $C_y+\sum a e_y$ |
| 3 | Diferenças em X e Y | $C_x+C_y+\sum e_x e_y$ |

O seletor minimiza essa contagem. Empates favorecem o menor código. Se houver apenas pontos, cada operação útil já exige uma única escrita direta. O Core reconhece esse caso durante a validação. A contagem ignora leituras, pilha, desvios, custo do seletor e efeitos de cache. O cronômetro inclui essas despesas. Todos os planos modificam a lista original. Cada célula recebe seu valor inicial mais os deltas aplicáveis.

## Como conferir

Na raiz do repositório em Linux x64, use uma pasta nova para preservar os resultados anteriores.

```sh
set -eu
d=$(mktemp -d)
ax="$PWD/axia/bin/linux-x64/axia"
(cd axia && sha256sum -c SHA256SUMS)
env -i PATH= "$ax" build axia/testes/transformadas.ax -o "$d/testes"
env -i PATH= "$ax" build experimentos/EXP-087-incidencia/src/conferir_planos.ax -o "$d/planos"
env -i PATH= "$ax" build axia/matematica/bancada.ax -o "$d/bancada"
cmp "$d/bancada" axia/bin/linux-x64/bancada
(cd "$d" && ./testes && ./planos && ./bancada)
grep '^grade_resumo ' "$d"/Axia-bancada-*.txt
```

Em Windows, use o [executável portátil do Core](../../axia/README.md#bancada-portátil) correspondente à arquitetura. A seção `[grades]` contém as 40 linhas de tempos brutos e quatro resumos.

- [Transformadas](../../axia/testes/transformadas.ax) compara a soma com a enumeração dos predecessores em 64 formas. Testa os dois sentidos da inversão, 1.870 retângulos individuais em grades de até 5 × 4 com dois deltas cada, sobreposição, extremos de i64, bordas e empates.
- [Seleção de planos](src/conferir_planos.ax) percorre cada célula em 512 lotes e conta onde o indicador da região ou sua diferença é não nulo. Esse controle não usa as fórmulas de custo do seletor.
- [Bancada](../../axia/matematica/bancada_grade.ax) confere os valores de cada método com uma referência que enumera os retângulos que cobrem cada ponto. São 4 formas × 5 métodos × 11 execuções × 12.288 células. Uma execução é de aquecimento. As outras dez alternam a ordem.
- A [integração contínua](../../.github/workflows/axia-core.yml) exige consistência em Windows e Linux, x64 e ARM64. Mede tempos em cada máquina sem converter as medições em garantias de desempenho.
