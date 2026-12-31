# EXP-114 · Soma logarítmica e softmax em binary64

Para uma lista não vazia de valores finitos, a hipótese é que a Axia consiga calcular o logaritmo da soma das exponenciais e as probabilidades de softmax sem estourar a faixa nos extremos testados. Uma contribuição pequena deve sobreviver quando o total ainda é representável, inclusive após cancelamento.

Seja `m` o maior valor e `j` uma posição em que ele ocorre. Usamos o logaritmo natural e definimos

```text
w[i] = exp(x[i] − m)
c    = soma de w[i] para i diferente de j
L    = m + ln(1 + c)
p[i] = w[i] / (1 + c)
```

O peso em `j` vale 1. Se o máximo se repete, as demais ocorrências entram em `c`. Cada peso está entre 0 e 1. Isso permite processar valores como 1.000 sem avaliar diretamente sua exponencial. O desafio que resta é preservar `c` quando `1 + c` arredonda para 1 ou quando o logaritmo quase cancela `m`.

## Critérios do ensaio

Os critérios iniciais usavam tolerâncias por valor e por vetor. Depois do piloto, acrescentamos controles de sinal, zeros e subnormais para impedir que o erro absoluto esconda resultados perdidos. A [conclusão](conclusao.md) distingue as etapas.

| Verificação | Critério |
|---|---|
| `logsumexp_f64(v)` | Até 8 ULP ou erro absoluto até 2 × 10⁻¹⁵ |
| `softmax_f64(v)` | Cada probabilidade em [0, 1], com até 8 ULP ou erro relativo até 2 × 10⁻¹³ |
| Zero ou subnormal em qualquer lado | Distância de 0 ULP, prevalecendo sobre as tolerâncias anteriores |
| Sinal e faixa | Rejeitar sinais opostos para valores não nulos e qualquer saída não finita |
| Normalização | Desvio absoluto da soma em relação a 1 de até 2 × 10⁻¹⁴ |
| Contrato | Preservar os bits da entrada, devolver uma probabilidade por termo e obter o mesmo padrão de bits com `soma_log_exp_f64` e `logsumexp_f64` |
| Erros de entrada | Em cada função, rejeitar lista vazia, dois infinitos e dois padrões de NaN com código 1 e o diagnóstico previsto |

O [verificador](src/referencia.py) conta a distância em ULP pelo número de passos entre valores binary64, identificando os dois zeros. Compara a saída à referência arredondada para binary64 nessa métrica. Os erros absoluto e relativo usam a referência decimal. Quando a referência arredonda para zero, o erro relativo fica fora da estatística.

## Reprodução

Execute a partir da raiz. Troque o caminho do compilador conforme o destino. O primeiro comando confere apenas as referências e o segundo compila e executa o teste nativo.

```sh
python -B experimentos/EXP-114-softmax/src/referencia.py --somente-python
python -B experimentos/EXP-114-softmax/src/referencia.py axia/bin/windows-x64/axia.exe
```

Os 347 vetores contêm 3.180 termos. Há entradas unitárias, máximos repetidos, extremos finitos, caudas muito pequenas, pares em ordem inversa, casos de cancelamento e variações de um passo no valor máximo. Os geradores usam as sementes 114 e 11401. O programa Axia recebe os valores já convertidos a binary64, pelos seus bits.

A referência parte dos valores binários exatos e usa `Decimal` com precisões iniciais de 80 e 140 dígitos. Aumenta a precisão para formar `ln(1 + c)` quando a cauda é pequena e para somar a correção a máximos com muitos dígitos. Exige que as duas avaliações arredondem aos mesmos valores binary64. A soma das probabilidades produzidas pela Axia é conferida com 1.100 dígitos decimais.

Em seis posições, a diferença para o máximo excede 2.000. A referência descarta essas contribuições. Com `n` termos, a massa descartada fica abaixo de `n × exp(−2000)`. O denominador inclui o peso 1, o que dá a mesma cota para o efeito absoluto do descarte em cada probabilidade e no logaritmo. A concordância das duas precisões é um controle de estabilidade para esse conjunto finito.
