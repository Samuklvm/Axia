# EXP-086 · Saltos afins e derivadas em ARM64

**Axia Core 0.5.0-dev** · [Programa de teste](../../axia/matematica/bancada.ax) · [Exemplo de uso](../../axia/matematica/README.md#saltos-afins)

Para executar 200 mil saltos de distância variável, o mesmo programa passou de **2.600,5 para 657,5 µs** de mediana na máquina Linux x64 de desenvolvimento. Isso representa **3,96×** na tarefa medida. A regra de movimento, os estados iniciais e as distâncias permaneceram iguais. A mudança está no código que o compilador gera para `saltar`.

## Quando uma órbita admite uma fórmula

Considere uma permutação $F$ dos inteiros de $0$ a $N-1$. Uma regra afim tem a forma $F(x)=(ax+b)\bmod N$. A tabela já verificada fornece dois candidatos únicos, $b=F(0)$ e $a=(F(1)-b)\bmod N$. O [compilador](../../axia/saltos.ax) compara a fórmula com **todas** as entradas da tabela. Isso reconhece escritas diferentes da mesma regra e descarta uma coincidência nos primeiros valores.

O [índice de ciclos](../../axia/orbitas.ax) continua sendo construído e validado primeiro. A forma compacta exige domínio denso de 4 a 4.096 estados, $a$ ímpar e tanto $N$ quanto o maior comprimento de ciclo $P\ge2$ iguais a potências de dois. O Core verifica ainda que $F^P$ é a identidade no domínio inteiro. A maior órbita sozinha seria insuficiente para garantir isso numa permutação qualquer. Se faltar uma condição ou a representação não encolher, permanece o índice geral.

Se $F^k(x)=u_kx+v_k$ em aritmética módulo $N$, então

$$
(u_0,v_0)=(1,0),\qquad
(u_{k+1},v_{k+1})=(a u_k,\ a v_k+b)\bmod N.
$$

Escolha a menor potência de dois $B$ com $B^2\ge P$. Para uma distância inteira, escreva $k\bmod P=qB+r$, com $0\le r<B$. Guardar os pares para $r$ e $qB$ permite calcular

$$
F^k(x)=\big(u_{qB}(u_r x+v_r)+v_{qB}\big)\bmod N.
$$

O compilador relê os pares de 16 bits do índice já codificado e compara os dois coeficientes da composição com a recorrência para cada distância de um período. A igualdade dos coeficientes vale para todo $x$. Os bits baixos bastam para reduzir módulo uma potência de dois, inclusive para a distância mínima de 64 bits. Não é necessário negar esse valor.

- Uma distância literal permite resolver os coeficientes na compilação. O programa ainda verifica a faixa de $x$, mesmo no salto zero.
- Uma distância calculada em execução usa dois pares de coeficientes. Os argumentos são avaliados uma vez, na ordem do programa.
- O custo do índice compacto é $8+4(B+P/B)$ bytes. A verificação adicional na compilação percorre $N$ estados e $P$ distâncias. A consulta permanece constante em relação ao número de passos, como na tabela de ciclos.

| Caso em [rotas.ax](../../axia/matematica/rotas.ax) | Período | Base | Índice geral | Índice afim |
|---|---:|---:|---:|---:|
| Estado completo | 4.096 | 64 | 32.770 B | 520 B |
| Fase observada | 16 | 4 | 130 B | 40 B |

Essas medidas são do índice. A [auditoria](../../axia/matematica/rotas.txt) separa a tabela direta e inversa, que custa 16.386 bytes no primeiro caso. O compilador ainda paga pela construção do índice geral. O espaço reduzido vem da regularidade da regra. Para a entrada uniforme, a permutação continua tendo $H(Y)=12$ bits e $H(X\mid Y)=0$ bits. A bancada mede tempo e resultados numéricos. Ela não mede calor nem consumo de energia.

## Comparação controlada no Linux x64

O teste compilou o mesmo `axia/matematica/bancada.ax` desta revisão com o [Core 0.4.0-dev](https://github.com/Samuklvm/Axia/tree/df3e6efd6c6c08b8fce4c90be69273ee918facb8/axia) (A) e o Core 0.5.0-dev (B). Uma máquina virtual, uma thread e quatro execuções na ordem A, B, B, A. Cada execução fez um aquecimento curto e seis rodadas com ordem alternada. A tabela usa a mediana das 12 rodadas por compilador, em microssegundos. Os lotes de trajetórias contêm 200 mil consultas com $k$ entre 257 e 384. Os de derivadas contêm 2 milhões de avaliações.

| Lote | A | B |
|---|---:|---:|
| Repetir cada passo | 222.466 | 222.181 |
| `saltar` | 2.600,5 | 657,5 |
| Derivadas manuais | 147.217 | 148.931 |
| `jato_em` | 91.635,5 | 90.969,5 |

Os 12 tempos de `saltar` em µs foram

- A — 2754, 2625, 2598, 2603, 2947, 2681, 2528, 2543, 2545, 2580, 2688, 2487.
- B — 655, 639, 666, 650, 640, 658, 780, 665, 657, 716, 820, 649.

Os executáveis gerados nesse ensaio ocupam 67.299 e 34.969 bytes, respectivamente. O compilador Linux x64 cresceu de 127.585 para 135.103 bytes. As 24 rodadas deram `410628160` para os estados e `295104279.222656` para as derivadas. As pequenas diferenças nos controles não sustentam uma conclusão sobre aceleração de outras tarefas. A alteração posterior no gerador de jatos ARM64 preservou o executável da bancada Linux x64 byte por byte.

## Derivadas em ARM64

Na [primeira execução nativa](https://github.com/Samuklvm/Axia/actions/runs/51997136779), `jato_em` levou 7,66% mais tempo que a fórmula manual em Linux ARM64 e 5,43% mais em Windows ARM64. O gerador passava os resultados intermediários por um acumulador mesmo quando os registradores das duas entradas e da saída estavam disponíveis.

O [gerador ARM64](../../axia/arm64.ax) agora emite a operação diretamente nos registradores designados pelo [grafo de derivadas](../../axia/jatos.ax). Quando faltam registradores, usa D0 e D1 para os operandos em memória. As operações preservam a ordem anterior, sem fundir produtos e somas. Constantes representáveis por `FMOV` são identificadas por igualdade exata de inteiros. As demais seguem a conversão e a divisão anteriores. Os [testes](../../axia/testes/jato.ax) comparam valor, gradiente e Hessiana, inclusive para um polinômio que usa 32 bytes de pilha temporária em ARM64.

A [segunda execução nativa](https://github.com/Samuklvm/Axia/actions/runs/51997566919) mediu seis rodadas em cada alvo. A última coluna compara o tempo de `jato_em` com a fórmula manual **dentro da mesma execução**. Os servidores podem mudar entre rodadas de CI. Para comparar versões do compilador, prefira o ensaio A/B em uma única máquina descrito acima.

| Plataforma | Passos (µs) | Salto (µs) | Manual (µs) | Jato (µs) | Redução vs. manual |
|---|---:|---:|---:|---:|---:|
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/51997566919/job/160769889649) | 375.503 | 1.032 | 119.304 | 110.318,5 | 7,53% |
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/51997566919/job/160769889814) | 367.625 | 1.002 | 118.602 | 108.107 | 8,85% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/51997566919/job/160769889741) | 281.451 | 1.014,5 | 67.402,5 | 51.210,5 | 24,02% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/51997566919/job/160769889831) | 307.881 | 834,5 | 63.687,5 | 54.066 | 15,11% |

Nos quatro alvos, a primeira distância testada com vantagem do salto sobre o laço em pelo menos cinco das seis ordens foi 1. Nesse ensaio por lotes, `k` é fixo durante cada lote, mas chega a `saltar` como parâmetro. A coluna `afim_us` representa a fórmula manual com coeficientes preparados fora do cronômetro.

## Dados por rodada

| Revisão | Ensaio na mesma máquina | Integração contínua |
|---|---|---|
| Saltos afins | [24 medições locais](resultados/run_01/local.csv) | [24 medições nativas](resultados/run_01/ci.csv) |
| Saltos e jatos ARM64 | [24 medições locais](resultados/run_02/local.csv) | [24 medições nativas](resultados/run_02/ci.csv) |

O campo `git_commit` identifica o compilador. Em `execucao`, A é a referência e B é o compilador em teste. Na CI esse campo identifica o trabalho do GitHub. Ao repetir o roteiro com o compilador final, as medianas locais foram de 2.589 e 668 µs, respectivamente, ou 3,88×. As duas séries são independentes e ficam separadas.

## Reprodução e critérios de aceitação

Para repetir o teste no Linux x64, comece na raiz desta revisão com a versão anterior disponível no histórico do Git. Cada execução escreve seu arquivo numa pasta nova. A e B compilam o mesmo fonte. O cabeçalho indica a versão do programa de teste, por isso os diretórios identificam o compilador.

```bash
set -eu
d=$(mktemp -d)
git show df3e6efd6c6c08b8fce4c90be69273ee918facb8:axia/bin/linux-x64/axia > "$d/A"
chmod +x "$d/A"
cp axia/bin/linux-x64/axia "$d/B"
for v in A B
do
    "$d/$v" version
    env -i PATH= "$d/$v" audit axia/matematica/bancada.ax
    env -i PATH= "$d/$v" build axia/matematica/bancada.ax -o "$d/bancada-$v"
done
for rodada in A1 B1 B2 A2
do
    mkdir "$d/$rodada"
    (cd "$d/$rodada" && env -i PATH= "$d/bancada-${rodada%?}")
done
for v in A B
do
    printf '%s ' "$v"
    awk 'FNR>=3 && FNR<=8 {print $3}' "$d/$v"?/Axia-bancada-*.txt |
        sort -n | awk 'NR==6 {x=$1} NR==7 {print (x+$1)/2, "us"}'
done
```

- Fora do cronômetro, a bancada percorre 4.096 estados × 4.096 distâncias. Para cada par, compara o salto com a trajetória acumulada passo a passo e exige que o salto de volta recupere o estado inicial. São 16.777.216 comparações e o mesmo número de retornos em cada execução.
- A [suíte de saltos](../../axia/testes/saltos.ax) cobre expressões com efeitos, extremos de 64 bits, mais de um ciclo, domínio primo, identidade e uma permutação não afim. A suíte de erros inclui saídas do domínio para distâncias literais e variáveis.
- Como conferência local adicional, 256 permutações foram comparadas com uma referência por exponenciação de transformações por quadrados sucessivos, usando a inversa para recuos. Foram 1.197.248 pares de entrada e distância, com chamadas literais e variáveis. Esse ensaio auxiliar foi separado da suíte contínua.
- A [integração contínua](../../.github/workflows/axia-core.yml) exige resultados corretos, autocompilação, paridade e empacotamento. Tempos dependem da máquina e da carga. As medições ficam disponíveis para análise sem impor um limiar de velocidade comum a todos os processadores.
