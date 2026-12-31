# EXP-109 · Resultado da soma exata

Nos quatro destinos, **5.155 totais exatos** coincidiram com a
[referência inteira e racional](src/referencia.py). Os casos reuniram
26.210 termos. Os executáveis gerados pelos exemplos em português e inglês
foram idênticos byte a byte em cada destino.

| Verificação | Resultado |
|---|---:|
| Total exato, incluindo os casos de excesso | 5.155 de 5.155 |
| Arredondamento finito com todos os bits iguais | 5.147 de 5.147 |
| Excesso após arredondamento, rejeitado na saída escalar | 8 de 8 |
| Dois infinitos e dois NaNs, cada um nas duas funções de soma | 8 de 8 |

Os oito excessos pertencem aos 5.155 totais. As duas últimas linhas
somam 16 verificações de erro em processos separados. Os mesmos casos foram executados em Linux e Windows nas arquiteturas x64 e ARM64.

## Uso

| Português | Inglês | Resultado |
|---|---|---|
| `soma_f64(v)` | `sum_f64(v)` | `Real` arredondado uma vez |
| `partes_soma_f64(v)` | `f64_sum_parts(v)` | `Lista[Inteiro]` com sinal e 71 dígitos |
| `bits_f64(x)` | `f64_bits(x)` | Os 64 bits de um `Real` lidos como inteiro com sinal |
| `f64_de_bits(b)` | `f64_from_bits(b)` | Os mesmos 64 bits de um inteiro lidos como `Real` |

As duas funções de soma recebem uma `Lista[Real]`. No [teste
nativo](../../axia/testes/somas.ax), o menor subnormal sobrevive mesmo
quando os dois primeiros termos, somados isoladamente, excederiam a faixa.

```axia
fn principais() {
    let maior = f64_de_bits(9218868437227405311);
    let minimo = f64_de_bits(1);
    let v = [maior, maior, minimo, -maior, -maior];
    afirmar(bits_f64(soma_f64(v)) == 1, "subnormal preservado");
    let p = partes_soma_f64(v);
    afirmar(lista_obter(p,0) == 1 && lista_obter(p,1) == 1, "uma unidade");
}
```

Use `bits_f64` para inspecionar os extremos. A impressão decimal padrão
usa nove casas e pode exibir um subnormal como zero. Valores muito grandes
podem exceder o intervalo inteiro do formatador.

## Por que o acumulador cabe

Na [implementação em Axia](../../axia/rt/soma_f64.ax), uma unidade vale
2⁻¹⁰⁷⁴. Para a lista `p` devolvida, `p[0]` guarda o sinal −1, 0 ou +1.
Com `B = 2^30`, a soma é dada por

```text
p[0] × 2^(-1074) × Σ(j = 0…70) p[j+1] × B^j
```

Cada dígito está entre 0 e `B−1`. Para um campo de expoente `e` e uma
fração inteira `f`, a magnitude em unidades é `f` se `e = 0`. Nos normais
é `(2^52 + f) × 2^(e−1)`. Como `e ≤ 2046`, cada termo tem magnitude
inferior a `2^2098`. O limite de 1 GiB por alocação e os oito bytes por
elemento limitam a lista a no máximo `2^27` termos. Qualquer soma parcial
tem magnitude inferior a `2^2125`. Os 71 dígitos comportam 2.130 bits.

Dividir a mantissa antes de deslocá-la mantém os intermediários `lo` e
`hi` abaixo de `2^59` e `2^52`, respectivamente. Cada termo contribui
com até três dígitos, cada um em uma posição diferente. A última posição
possível é `floor(2045/30) + 2 = 70`. Cada posição acumula menos de
`2^57` em magnitude. O transporte tem magnitude de no máximo `2^27`,
deixando margem em inteiros de 64 bits com sinal.

## Normalização e arredondamento

Em cada posição, a divisão de um valor `x` produz `x = q × B + d`,
com `0 ≤ d < B`. A rotina corrige restos negativos e transporta `q`.
O limite da magnitude garante que o transporte final seja 0 ou −1.
No segundo caso, a primeira passagem guardou o total módulo `B^71`.
Negar esses dígitos e normalizar outra vez recupera a magnitude positiva.
Como todas as adições intermediárias cabem nos inteiros, a ordem dos termos
preserva o total. A lista vazia e qualquer cancelamento exato produzem +0.

Se o bit mais alto da magnitude ocupa a posição `h`, contando a partir
de zero, o corte descarta `max(0, h−52)` bits. Subnormais são exatos
nessa escala. Se o primeiro bit descartado vale 1, a rotina incrementa
a mantissa quando algum bit inferior vale 1 ou quando a mantissa retida
é ímpar. Assim, empates vão para o par. Um transporte da mantissa pode
elevar o expoente. A rotina aplica o sinal ao final.

Se o resultado arredondado sair da faixa finita, a chamada escalar
termina com `Axia: soma fora da faixa f64`. A chamada em partes preserva
o total. Se houver infinito ou NaN na entrada, ambas terminam com
`Axia: termo nao finito na soma f64`. Os dois erros usam código de saída 1.

## Custo e alcance

A lista ocupa 600 bytes na arena, com 24 de cabeçalho e 72 inteiros de
oito bytes. A chamada escalar reutiliza essa reserva ao terminar se o
cursor ainda estiver no fim do bloco. A lista devolvida em partes permanece
válida. O trabalho cresce linearmente com o número de termos, seguido de
um custo limitado pelos 71 dígitos. O ensaio não mediu tempo nem pico de RAM.

O total em partes conserva os valores binários recebidos. O escalar pode
perder informação no arredondamento final. Por exemplo, `2^53 + 1` fica
exato nas partes e arredonda para `2^53` na saída escalar. A operação
não recupera informação perdida antes da soma e não muda o comportamento
das demais operações em ponto flutuante.

## Vida útil da área temporária

O [teste instrumentado](src/arena.py) força 16 trocas de página e 16 reutilizações em uma cópia do runtime. Depois de cada resultado escalar, o cursor da arena deve voltar ao início da reserva de 600 bytes. A lista de partes entregue anteriormente deve continuar intacta. A verificação passou nos quatro ambientes. Esse teste cobre a liberação do temporário e não mede a memória residente do processo.

## Controles de desempenho do Core

Os [408 pares de medianas](resultados/run_01/controles.csv) cobrem 102 controles já presentes na bancada por plataforma. A referência é a 0.24. São quatro processos de cada versão na ordem ABBABAAB. Uma variação positiva indica mais tempo. Três controles subiram mais de 5% e dois caíram mais de 5%. O maior aumento foi de 9,40% em `ciclo_persistente` no Windows ARM64. Também subiram `plano_curta` no Windows x64 (5,91%) e `ass_pares_1_assinaturas` no Windows ARM64 (5,15%). É uma rodada exploratória. Os testes de soma medem correção e retenção da área temporária.

[Registros e saídas por plataforma](resultados/run_01/metadados.json) · [Execução no GitHub Actions](https://github.com/Samuklvm/Axia/actions/runs/52896380323)
