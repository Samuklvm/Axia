# EXP-084 · Qual é o menor estado que prevê o futuro?

**Axia Core 0.3.0-dev · 26 de dezembro de 2026**

Um relógio tem 4.096 posições e exibe quatro quadrantes. Se duas posições mostram a mesma coisa agora, elas vão continuar iguais depois de cada passo? A resposta determina o que se pode descartar. Neste exemplo, o Core encontrou **16 fases preditivas**. No controle com 256 posições e 16 saídas, precisou das 256 posições. Os dois resultados saíram do mesmo algoritmo.

O [guia em Axia](../../axia/matematica/README.md) mostra como escrever os contratos e rodar os exemplos. Todo o código novo do compilador, dos programas e da bancada é `.ax`. Os executáveis usam os serviços do sistema. O fluxo de testes do repositório orquestra os processos nos dois sistemas.

## 1. Decidir o que preservar

Sejam $F$ uma permutação de $N$ estados e $g$ a grandeza observada. Para avançar usando só $g$, o compilador precisa provar

$$g(x)=g(z)\Longrightarrow g(F(x))=g(F(z)).$$

Com `@quociente(F)`, o Core percorre o domínio todo. Guarda um representante por saída e compara o sucessor observado dos demais. Encontrar duas respostas distintas interrompe a compilação. Para $F(x)=(x+5)\bmod256$ e $g(x)=\lfloor x/16\rfloor$, as entradas 0 e 11 mostram 0, mas no próximo instante mostram 0 e 1. O [teste de rejeição](../../axia/testes/rejeitar/quociente.ax) conserva esse contraexemplo.

### O que a Axia faz quando falta informação

Com `@previsao(F)`, procuramos o menor conjunto de estados determinísticos que permite ler $g$ agora e em todo instante futuro, sem consultar o estado original novamente. Dois estados podem compartilhar um código exatamente quando geram a mesma sequência. O compilador começa com $C_1(x)=g(x)$ e duplica o horizonte a cada rodada.

$$C_{2L}(x)=\operatorname{classe}\big(C_L(x),C_L(F^L(x))\big).$$

Duas passagens por agrupamentos inteiros atribuem o mesmo código aos pares iguais. A potência do passo é atualizada por composição. O par representa duas metades consecutivas da sequência, portanto a igualdade do código equivale à igualdade de todo o trecho.

Cada refinamento separa classes e nunca as une. Se a partição estabiliza, o prefixo de comprimento $L$ já determina o prefixo seguinte deslocado de uma posição, porque $L+1\le 2L$. Assim determina todo o futuro por indução. Também é suficiente chegar a $N$ observações. No refinamento de uma posição por vez, cada mudança estrita acrescenta pelo menos uma classe e há no máximo $N$. Antes de emitir código, o Core confere a leitura de cada estado e o fechamento de todas as transições.

**Por que é mínimo?** Duas classes diferentes divergem em alguma saída. Fundi-las obrigaria o preditor a dar duas respostas para o mesmo estado e o mesmo tempo. O argumento vale para a sequência observada, o passo fixo e todos os estados iniciais desse domínio. Novas entradas externas podem mudar a partição.

| Caso | Estados originais | Saídas | Classes necessárias | Bits fixos por estado preditivo | Índice de ciclos | Conversões |
|---|---:|---:|---:|---:|---:|---:|
| Quadrante de uma fase de período 16 | 4.096 | 4 | 16 | 4 | 130 B | 8.228 B |
| Bloco de 16 posições com avanço 5 | 256 | 16 | 256 | 8 | 2.050 B | 1.028 B |

No primeiro caso, guardar 2 bits para o quadrante perde o instante da próxima troca. Com 4 bits é possível prever todos os quadrantes. Para reconstruir a posição original a partir dessa fase ainda é preciso distinguir 256 possibilidades, ou 8 bits. A partir apenas do quadrante, são 1.024 possibilidades e 10 bits. O contrato `@residuo_max` sempre mede a largura auxiliar **da observação declarada**. A linguagem usa inteiros de 64 bits em execução. A largura lógica só vira economia de armazenamento quando os códigos são empacotados.

As conversões correspondem a duas tabelas u16, com um cabeçalho de dois bytes por tabela. Somam-se aos mapas originais de observação e passo e ao índice. O modo explícito guarda esses custos mesmo se houver pouca redução. Em [previsao.txt](../../axia/matematica/previsao.txt), o controle mostra como um preditor pode aumentar o executável sem poupar estado.

### Avanço e recuo

O passo induzido é sobrejetor na imagem, pois cada estado original tem antecessor. Em conjunto finito, também é injetor. Assim, cada classe pertence a um ciclo. O [compilador](../../axia/orbitas.ax) guarda início, período e fase de cada rótulo, além da ordem de visita. Um salto com deslocamento $k$ reduz $k$ módulo período antes de somar a fase. Isso inclui o menor inteiro de 64 bits, sem precisar negá-lo.

- Construir o índice custa tempo linear no domínio. O refinamento opcional usa até $O(N\log N)$ operações e, no alocador atual, retém os vetores intermediários até o fim da compilação. Consultar um salto custa tempo constante para i64.
- [rotas.ax](../../axia/matematica/rotas.ax) confere 266.240 pares de estado e tempo, testa restauração e verifica ida e volta de 1.000.000.000.001 passos nos 4.096 estados. O índice completo custa 32.770 B e o de 16 fases custa 130 B, além dos mapas de 16.386 e 32.772 B.
- [previsao.ax](../../axia/matematica/previsao.ax) confere mais 331.776 pares. Uma validação independente comparou a equivalência dos códigos com sequências de $N^2$ observações em 490 modelos e 9.158 pares de estados. Incluiu todas as permutações com todas as leituras binárias para $N=2,3,4$ e 50 casos adicionais de 5 a 9 estados.

## 2. Derivadas como parte da compilação

O [gerador de jatos](../../axia/jatos.ax) traduz uma função polinomial pura em um grafo de atribuição única (SSA). Compartilha expressões estruturalmente idênticas, marca dependências das saídas, aplica a regra do produto e deriva as primeiras parciais para obter a metade superior da Hessiana. Gera um caminho escalar e outro que preenche uma lista reutilizável. As operações são SSE2 em f64, sem gravar uma fita de operações em execução. Esta representação cobre o fragmento `@jato`.

Para $f=(x^2+y)^2+y^2/2-x$, em $(2,3)$, o valor é 51,5, o gradiente é $(55,17)$ e a Hessiana é

$$\begin{pmatrix}60&8\\8&3\end{pmatrix}.$$

A [grade analítica](../../axia/testes/jato.ax) cobre 1.089 pontos, uma constante e um produto de quatro variáveis. Em uma conferência independente por redução de expoentes de monômios, 32 polinômios de uma a quatro variáveis, avaliados em seis pontos cada, coincidiram nos 1.632 valores, derivadas e entradas da Hessiana. Os números pequenos desses casos são representáveis exatamente. Isso não estabelece precisão exata para entradas f64 arbitrárias.

O alocador libera a posição de cada intermediário no último uso. Quatro registradores guardam valores entre operações, com posições de pilha reutilizadas quando faltam registradores. Na fórmula acima, os 29 nós vivos ocupavam 232 bytes de temporários de pilha e passaram a ocupar 24. A conta exclui argumentos, controle da chamada e a lista de saída. A leitura de listas ganhou acesso direto com uma comparação sem sinal que também recusa índices negativos.

## 3. Um teste que distingue conservação de erro numérico

Em [energia.ax](../../axia/matematica/energia.ax), $H=(p^2+4q^2)/2$, a posição começa em 1 e o momento em 0. O gradiente e a curvatura vêm de `@jato`. O ponto médio implícito resolve o sistema quadrático com força $u$ e atrito $\gamma$ em forma fechada. A cada passo de tamanho $h=1/32$ o programa usa o momento médio $\bar p$, acumula trabalho $h u\bar p$ e dissipação $h\gamma\bar p^2$ e verifica $|H-H_0-W+D|<10^{-9}$.

| 2.048 passos | H final | Trabalho | Dissipação | Maior erro acumulado absoluto |
|---|---:|---:|---:|---:|
| Livre | 2,000000000 | 0 | 0 | 1,78 × 10⁻¹⁴ |
| Atrito 0,125 | 0,000656503 | 0 | 1,999343497 | 4,00 × 10⁻¹⁵ |
| Atrito 0,125 e força 1 | 0,117237805 | −0,758131478 | 1,124630717 | 5,11 × 10⁻¹⁵ |

O controle por Euler explícito termina em 5.869,723171 no caso livre. Para esse oscilador, cada passo de Euler multiplica $H$ por $1+4h^2$. Isso explica o crescimento por completo. O [saldo do modelo](../../axia/matematica/energia.txt) está em unidades da simulação. Ele não mede a energia elétrica da máquina nem o calor do apagamento de um bit.

## 4. Usar a estrutura dos pesos

O [ensaio de matrizes](../../axia/matematica/matrizes.ax) lê duas matrizes ternárias 32 × 32 da [execução 04 do EXP-002c](../EXP-002c-microkernel-nativo/resultados/run_04/model_params_v4.npz). O leitor só aceita esse arquivo de referência. Para cada linha com $k$ pesos diferentes de zero, o [formato T32](../../axia/matematica/ternario.ax) guarda o posto combinatório das posições em $\lceil\log_2\binom{32}{k}\rceil$ bits e mais $k$ sinais. As linhas têm $K$ ou $K-1$ entradas ativas. Um byte indica $K$ e o uso de uma máscara opcional de quatro bytes.

| Matriz | Padrão de ocupação | Dados | Cabeçalho | Total | Estimativa marginal $1024H_0/8$ |
|---|---|---:|---:|---:|---:|
| W_in | 32 linhas de 12 | 160 B | 1 B | 161 B | 170,17 B |
| W_core | 31 linhas de 7 e uma de 6 | 116 B | 5 B | 121 B | 124,63 B |

Os 282 bytes incluem cabeçalhos e preenchimento. São 44,92% menos que os 512 bytes a dois bits por peso. A estimativa marginal ignora quantas posições de cada linha podem estar ocupadas. A representação explora essa dependência e assume que as duas pontas conhecem o formato. A comparação é da carga das duas matrizes e exclui o programa, as tabelas de apoio, a memória de trabalho e os outros parâmetros. O arquivo completo de 22.350 bytes permanece intacto.

A multiplicação decodifica posições e sinais por linha e soma ou subtrai entradas sem materializar a matriz densa. As 32 colunas da base canônica por matriz verificam todos os coeficientes. Com mais 256 vetores por matriz, os 576 produtos coincidiram nos 18.432 componentes. Um segundo codificador reproduziu os bytes. O [teste de borda](../../axia/matematica/teste_t32.ax) percorre $K$ de 0 a 32. A medição demonstra economia de representação. Comparar a vazão com multiplicação densa ainda requer uma bancada própria.

## 5. Desempenho e reprodução

Na [bancada](../../axia/matematica/bancada.ax), uma rodada curta aquece os dois caminhos. Seguem seis rodadas alternando a ordem. A tabela usa a mediana de cada coluna em milissegundos. Os logs registram microssegundos. A [execução do GitHub](https://github.com/Samuklvm/Axia/actions/runs/51963600064) usa a revisão [3b136f3](https://github.com/Samuklvm/Axia/tree/3b136f35abb6f85bf07cff958bace3214a8fc9df).

| Ambiente | Passo a passo | Salto | Razão dos tempos | Derivadas manuais | Jato gerado | Redução do tempo de derivadas |
|---|---:|---:|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/51963600064/job/160662212672) | 277,943 | 5,670 | 49,02× | 63,342 | 57,356 | 9,45% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/51963600064/job/160662212459) | 273,659 | 5,493 | 49,82× | 55,938 | 54,546 | 2,49% |

**Trajetórias.** São 200 mil consultas a $F(x)=(5x+1)\bmod4096$, com 257 a 384 passos por consulta. A referência calcula cada passo aritmético. O salto consulta um índice de 32.770 bytes gerado na compilação. O tempo de construir o índice fica fora da medição. O ganho depende do número de passos e do índice caber na memória rápida. Uma fórmula especializada para essa recorrência seria outro controle importante.

**Derivadas.** São 2 milhões de avaliações do mesmo polinômio nos dois caminhos. A referência soma diretamente as seis fórmulas analíticas. O jato preenche a lista e soma os seis valores lidos. Não se multiplicam os ganhos dos dois testes. Nenhum deles mede o tempo de execução do Mako inteiro.

**Comparação da otimização na mesma máquina.** Em outra máquina Linux virtualizada com AMD EPYC 9V45, executamos duas vezes cada binário, na ordem anterior, atual, atual, anterior. Medianas de 12 rodadas por versão, com o mesmo fonte de bancada e o mesmo destino Linux.

| Revisão | Cálculo manual | Jato | Temporários de pilha do jato |
|---|---:|---:|---:|
| [ad3381d](https://github.com/Samuklvm/Axia/tree/ad3381d174b87d8308b7e95b16d69de43a683113) | 146,689 ms | 119,135 ms | 232 B |
| [3b136f3](https://github.com/Samuklvm/Axia/tree/3b136f35abb6f85bf07cff958bace3214a8fc9df) | 146,914 ms | 92,075 ms | 24 B |

A redução de 22,71% compara o jato anterior com o atual no mesmo ambiente. Em uma [execução anterior do GitHub](https://github.com/Samuklvm/Axia/actions/runs/51963114444), o jato anterior gastou 106,437 ms contra 55,936 ms do cálculo manual em Linux. A variação entre máquinas e a dispersão das amostras não permitem garantir ganho em outra CPU. As somas de controle são `410628160` e `295104279.222656`. Os testes funcionais conferem componentes individualmente, além das somas da bancada.

### Rodar localmente

Em uma pasta gravável, execute o binário portátil [bancada.exe](../../axia/bin/windows-x64/bancada.exe) no Windows x64 ou [bancada](../../axia/bin/linux-x64/bancada) no Linux x64. A partir da raiz do repositório, é possível conferir os arquivos e rodar pelo terminal.

```powershell
Get-FileHash .\axia\bin\windows-x64\bancada.exe
.\axia\bin\windows-x64\bancada.exe
Get-ChildItem .\Axia-bancada-*.txt
```

```sh
(cd axia && sha256sum -c SHA256SUMS)
./axia/bin/linux-x64/bancada
```

Compare o hash com [SHA256SUMS](../../axia/SHA256SUMS). A bancada cria `Axia-bancada-<PID>.txt` em modo exclusivo no diretório de trabalho. Ela não altera a configuração do sistema nem envia o resultado. A recompilação parte de `axia/axia.ax` e gera um executável para cada alvo. O [fluxo do Core](../../.github/workflows/axia-core.yml) compara os quatro arquivos binários byte a byte, os exemplos matemáticos com suas saídas de referência, 20 arquivos que devem ser recusados e 11 programas que devem terminar com erro controlado.

As conferências independentes pontuais de monômios, partições e bytes usaram ferramentas externas de referência fora do Core, incluindo Python e NumPy. A autocompilação, os testes versionados e a bancada não requerem essas ferramentas. A [reconstrução histórica opcional](../../axia/origem/README.md) também foi conferida.

## 6. Próximas hipóteses e critérios para decidir

| Pergunta | Ensaio necessário | Qual resultado exigiria revisão |
|---|---|---|
| O resumo permanece válido sob comandos externos? | Refinar estados para cada ação, testar todas as transições e procurar sequências que distingam classes | Qualquer divergência ou custo total maior que o estado original |
| O ganho se mantém em cargas reais? | Comparar jatos com derivadas manuais em lotes e medir latência, bytes e memória máxima. Incluir entrada, construção e conversões | Se o custo de preparação anular o ganho na frequência de uso real |
| A compactação ajuda o Mako? | Medir produtos sobre pesos não usados no desenho do formato, incluindo cabeçalhos, tabelas, custo do decodificador e um formato denso de referência | Se perder exatidão ou se a economia desaparecer na carga completa |
| O que muda na energia física? | Comparar a mesma tarefa com medidor de energia validado, tempo ocioso, repetições alternadas e incerteza. Contar inicialização, memória, descarte, recomposição e reinício do ciclo | Um ganho que desapareça ao incluir o ciclo completo não sustenta a hipótese |

Um teste de energia por tarefa pode mostrar economia em uma máquina. Para investigar uma alegação sobre termodinâmica, seria necessário definir o sistema físico, os reservatórios, as condições de preparação e reset e o balanço total com incerteza. Os programas aqui verificam modelos matemáticos e tempos de execução.

### Referências de método

- [Celledoni e Høiseth, discretização consistente com passividade](https://arxiv.org/abs/1706.08621). O experimento usa apenas o caso quadrático descrito acima.
- [Huot, Staton e Vákár, diferenciação automática de ordem superior](https://arxiv.org/abs/2101.06757). A implementação deriva polinômios de até quatro variáveis.
- [Relógio de alta resolução do Windows](https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps) e [relógio monotônico no Linux](https://man7.org/linux/man-pages/man2/clock_gettime.2.html).
- [EXP-083](../EXP-083-reversibilidade-finita/README.md) documenta as preimagens, os resíduos e os limites dos modelos físicos anteriores.
