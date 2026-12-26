# EXP-083 · Para onde vai a informação?

**Resultado principal.** Verificamos todas as 40.320 permutações de um sistema com três bits. Em 1.440 delas, o dado foi zerado e a memória auxiliar voltou ao estado inicial. Em todas essas soluções, o terceiro bit ainda distinguia o valor original. O experimento também encontrou trajetórias de produção negativa de entropia em um modelo estocástico. A média de todas as trajetórias permaneceu não negativa nos 49 pares de pesos testados.

Esses resultados delimitam os modelos definidos aqui. A execução em CPU comum não mediu calor, trabalho ou energia elétrica. Nenhum dos quatro experimentos constitui evidência de violação de uma lei física.

## 1. O que uma observação apaga

No [EXP-082](../EXP-082-observacao-topk/), uma otimização era válida quando preservava o resultado observado. Aqui perguntamos quanto é necessário guardar para recuperar também a entrada. A resposta afeta a estrutura da linguagem. Duas entradas com o mesmo resultado podem ter históricos diferentes.

O [Core em desenvolvimento](../../axia/matematica/README.md) avalia uma expressão inteira pura em todos os estados de um domínio limitado. Com `@reversivel(N)`, a primeira colisão já é suficiente para rejeição. Com `@observacao(N)`, o compilador numera as entradas de cada classe, em ordem crescente, e verifica a reconstrução. A decisão usa inteiros. O relatório numérico de entropia usa aproximações de ponto flutuante.

Há três perguntas diferentes.

| Quantidade | Unidade | Pergunta |
|---|---|---|
| Entropia de Shannon | bits | Quanta incerteza há na distribuição escolhida? |
| Largura auxiliar mínima | bits de pior caso | Conhecendo a saída, quantos bits fixos bastam para reconstruir toda entrada? |
| Produção de entropia de uma trajetória | múltiplos de kB | Qual é a razão entre os pesos do caminho e do seu reverso, sob a dinâmica especificada? |

## 2. Eco reversível

[Programa](../../axia/matematica/eco.ax) · [Saída integral](../../axia/matematica/eco.txt)

Dois registros de seis bits formam 4.096 estados. Uma rotação reorganiza seus bits. O observador enxerga apenas os quatro bits superiores do primeiro registro. Partimos dos 256 primeiros estados, equiprováveis. O programa aplica quatro passos diretos e quatro inversos.

| Etapa | Inicial | 1 | 2 | 3 | 4 | 5 | 6 | 7 | Final |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Entropia visível em bits | 0 | 1 | 2 | 3 | 4 | 3 | 2 | 1 | 0 |
| Entropia conjunta em bits | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |

O retorno é deliberado. Na metade do ensaio, o programa troca o passo por sua inversa. A entropia conjunta é deduzida dos 256 estados iniciais equiprováveis e da bijeção conferida em todo o domínio. As contagens das faixas são refeitas em cada etapa.

**Controle.** A execução que preserva os dois registros recupera 256 de 256 estados. Ao guardar só a faixa e escolher sempre o primeiro representante antes de voltar, recuperamos 16 de 256. Na etapa 4, cada faixa contém 16 amostras ativas. Um código específico para esse conjunto precisaria de quatro bits auxiliares. O contrato geral reserva oito bits de pior caso porque cobre todos os 4.096 estados.

## 3. Uma memória limpa é um recurso

[Modelo de dois bits](../../axia/matematica/memoria.ax) · [Resultados](../../axia/matematica/memoria.txt) · [Busca de três bits](../../axia/matematica/ciclos.ax) · [Contagens](../../axia/matematica/ciclos.txt)

Começamos com um dado X equiprovável e uma memória M igual a zero. Medir copia X para M por uma operação reversível. A etapa seguinte usa M para zerar X. Agora M guarda o bit desconhecido. Desfazer as duas operações devolve o bit a X. Apagar M após a ação faz duas entradas diferentes terminarem no mesmo estado.

A pergunta seguinte é se um terceiro bit E resolve o problema. O estado é codificado por 4X + 2M + E. As entradas iniciais são 0 e 4. Para cada permutação dos oito estados, exigimos sucesso nas duas entradas, com a mesma transformação.

| Critério simultâneo | Permutações aprovadas | Contagem independente |
|---|---:|---|
| Zerar X | 8.640 | 4 × 3 × 6! |
| Zerar X e restaurar M | 1.440 | 2 × 1 × 6! |
| Zerar X e restaurar M e E | 0 | Restaria uma imagem para duas entradas distintas |
| Zerar X e restaurar M mesmo se E já estiver ocupado | 0 | Quatro entradas possíveis e duas imagens permitidas |

O exemplo `trocar` usa E inicialmente limpo e transfere X para ele. Ao reutilizar o mesmo E sem preparação, o valor anterior reaparece. O controle `descartar` zera X preservando os auxiliares. O compilador encontra duas entradas por saída ocupada e recupera X usando exatamente um bit de posto.

**Escopo.** A busca cobre transformações determinísticas bijetivas, com restauração exata por entrada. Esse critério é mais forte do que restaurar apenas a distribuição marginal. Um reservatório térmico real tem graus de liberdade que esses três bits não representam.

## 4. Quando a produção de entropia fica negativa

[Programa](../../axia/matematica/flutuacoes.ax) · [Saída integral](../../axia/matematica/flutuacoes.txt)

Considere uma caminhada de 12 passos num anel com pelo menos três posições e distribuição inicial uniforme. A probabilidade de avanço é a/(a+b) e a de recuo é b/(a+b). A posição permanece uniforme. O caminho reverso troca a ordem e a direção de todos os passos. Se k passos foram para a direita, o peso direto é $w=a^k b^{12-k}$, o reverso é $w_R=a^{12-k} b^k$ e a normalização é $Z=(a+b)^{12}$.

A variável de irreversibilidade é $s=\ln(w/w_R)=(2k-12)\ln(a/b)$. Sob a identificação de balanço detalhado local para saltos dirigidos, ela expressa a produção de entropia em unidades de kB. Fora dessa hipótese, permanece uma razão logarítmica de probabilidades de trajetórias.

Enumeramos as 4.096 sequências para cada par inteiro a e b de 1 a 7. São 200.704 avaliações de caminhos. A posição inicial se cancela na razão. Por isso não se multiplica a contagem pelo tamanho do anel.

| a e b | Probabilidade de s negativo | Média de s em todos os casos | Média de s só nos negativos |
|---|---:|---:|---:|
| 1 e 1 | 0% | 0 | Sem amostras |
| 2 e 1 | 6,644764% | 2,772589 | −1,870455 |
| 3 e 1 | 1,425278% | 6,591674 | −2,692552 |
| 1 e 3 | 1,425278% | 6,591674 | −2,692552 |
| 7 e 1 | 0,021214% | 17,513191 | −4,252068 |

No caso 3 e 1, há 1.586 sequências negativas entre 4.096. Contá-las como equiprováveis distorceria o resultado. A probabilidade correta é 239.122 / 16.777.216. Inverter o viés preserva essa probabilidade.

**Verificações exatas.** O programa verifica que as somas de pesos nos dois sentidos são iguais a Z, que inverter duas vezes recupera cada sequência e que a corrente ponderada coincide com o valor analítico. A identidade de flutuação decorre de $\sum_s P(s)e^{-s}=1$ porque o peso direto multiplicado pelo fator exponencial é o peso reverso. Essa soma é conferida com inteiros pelo total dos pesos reversos. A média analítica é $12(a-b)\ln(a/b)/(a+b)$.

**O que custa selecionar apenas os casos favoráveis?** Para o evento A de produção negativa, a média recortada deixa de representar o ciclo completo. A divergência entre as leis condicionais direta e reversa é

$$D(P(\cdot|A)\,\Vert\,P_R(\cdot|A))=E[s|A]+\ln(P_R(A)/P(A)).$$

No caso 3 e 1, a média recortada é −2,692552 e a divergência condicional é 1,502314 nats. A surpresa do evento é 6,132613 bits. Essa surpresa não é uma medição da energia necessária para selecionar uma trajetória. Para transformar a seleção em um motor, seria preciso incluir o mecanismo que identifica, guarda e descarta tentativas, além da preparação do próximo ciclo.

## 5. O que medir em seguida

O programa de dois bits calcula uma referência ideal de **2,870978885 zJ** para $k_B T\ln 2$ a 300 K. Ela se aplica ao apagamento perfeito de um bit equiprovável em memória simétrica, sem informação lateral útil, no limite isotérmico apropriado. Um bit lógico do relatório não equivale automaticamente a essa quantidade de calor. A execução atual não teve um medidor físico de energia.

Um ensaio físico precisa fixar, antes da coleta, a distribuição inicial, a taxa máxima de erro, a definição de ciclo completo, a fronteira do sistema e a temperatura do reservatório. A medição deve incluir preparação, observação, feedback, tentativas rejeitadas, restauração de memória, entradas de energia e estado final. Um medidor de energia do processador seria útil para comparar implementações. Isoladamente, ele não mede a produção total de entropia do aparato.

Para procurar uma anomalia, conservar os dados brutos de cada ciclo, alternar a ordem dos protocolos de controle, calibrar o instrumento, propagar as incertezas e repetir em aparato independente. Comparar médias de ciclos completos com a previsão correspondente às hipóteses reais. Um desvio persistente exige verificar primeiro a contabilidade de energia, as correlações, erros de leitura e seleção de trajetórias.

## Reprodução e referências

O [guia do Core](../../axia/matematica/README.md) contém os comandos. O [fluxo de testes](../../.github/workflows/axia-core.yml) recompila o Core em Linux e Windows, compara as imagens nativas e cruzadas, executa os quatro experimentos e confere os relatórios completos. Todos os programas do experimento são escritos em Axia.

- [Shannon, 1948 · A Mathematical Theory of Communication](https://people.math.harvard.edu/~ctm/home/text/others/shannon/entropy/entropy.pdf). Entropia de fontes e incerteza condicional.
- [Bennett, 1973 · Logical Reversibility of Computation](https://www.cs.princeton.edu/courses/archive/fall06/cos576/papers/bennett73.html). Conservação da entrada e reversão dos passos auxiliares.
- [Seifert, 2005 · Entropy Production along a Stochastic Trajectory and an Integral Fluctuation Theorem](https://doi.org/10.1103/PhysRevLett.95.040602). Produção por trajetória e identidade integral.
- [Sagawa e Ueda, 2009 · Minimal Energy Cost for Thermodynamic Information Processing](https://doi.org/10.1103/PhysRevLett.102.250602). Hipóteses da memória e contabilidade de medição e apagamento.
- [Bérut e colaboradores, 2012 · Experimental verification of Landauer’s principle](https://www.nature.com/articles/nature10872). Apagamento físico de um bit.
- [NIST · constante de Boltzmann](https://physics.nist.gov/cuu/Constants/Value/k.html). Valor de kB em J/K.
