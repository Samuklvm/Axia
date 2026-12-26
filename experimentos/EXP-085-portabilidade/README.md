# EXP-085 · Um mesmo programa em quatro plataformas

**Axia Core 0.4.0-dev · 26 de dezembro de 2026**

A pergunta é se um único fonte consegue gerar o compilador, os testes de matemática e os executáveis de console em **Linux e Windows, tanto x64 quanto ARM64**. O teste compara os bytes do mesmo alvo produzido em máquinas diferentes. Os arquivos de dois alvos distintos podem e devem diferir.

Use o [guia do Core](../../axia/README.md) para escolher um executável. Os fontes do compilador e da [bancada](../../axia/matematica/bancada.ax) são Axia. A distribuição não precisa de Python, tradutor de instruções, SDK ou montador instalado. A automação de CI usa PowerShell para organizar os testes e o empacotamento usa o shell do Linux.

## O que mudou no compilador

O analisador e os contratos matemáticos são comuns. O emissor seleciona as instruções de acordo com `--target`. Não há despacho por marca de CPU. A compilação nativa é a opção padrão. Um outro alvo pode ser escolhido explicitamente, como em `axia build exemplo.ax --target windows-arm64 -o exemplo.exe`.

- [Referências](../../axia/estado.ax) distinguem chamada, salto, condição e endereço de literal. O [emissor AArch64](../../axia/arm64.ax) usa referências relativas ao contador de programa, preserva o alinhamento da pilha em 16 bytes e guarda o endereço de retorno nas chamadas. A posição dos literais considera o início distinto do código no ELF e no PE.
- O [formato](../../axia/formato.ax) escolhe a arquitetura do cabeçalho. Em Linux, a [camada comum](../../axia/rt/linux.ax) isola os números e argumentos das chamadas do kernel em [x64](../../axia/rt/sys_x64.ax) e [ARM64](../../axia/rt/sys_arm64.ax). Em Windows, a mesma biblioteca em Axia usa as funções do sistema com a convenção de chamada de cada processador.
- Os [jatos](../../axia/jatos.ax) preservam a ordem das operações. O mesmo grafo de atribuição única aproveita quatro registradores temporários em x64 e 22 em AArch64. O relatório de auditoria informa os dois custos de pilha. O [teste de portabilidade](../../axia/testes/portavel.ax) força o uso da pilha mesmo em ARM64 e verifica a passagem entre deslocamentos pequenos e grandes.
- Quando o segundo argumento de `lista_obter` é um inteiro literal entre 0 e 4.095, o endereço usa um deslocamento conhecido. A lista é avaliada uma vez e o comprimento é conferido antes de ler o elemento. Outros índices seguem o caminho geral. Há testes para a fronteira da lista, índices negativos, o limite da especialização e expressões com efeitos.

## Como verificar

O [fluxo de integração](../../.github/workflows/axia-core.yml) inicia o compilador de cada arquitetura no sistema correspondente. Cada uma das quatro máquinas executa duas autocompilações com o caminho de programas externos vazio, gera quatro compiladores e quatro bancadas e compara os resultados com os binários distribuídos. São **32 comparações de compilação cruzada e nativa** além das autocompilações. A máquina executa a bancada do seu próprio alvo.

A mesma matriz roda os oito relatórios matemáticos, o teste de pesos ternários, exemplos, verificações de tipos, 20 rejeições de compilação e 12 erros controlados de execução. Os testes de integração conferem o resultado dos cálculos e a estrutura dos relatórios, sem impor uma duração mínima ou máxima como critério de correção.

## Como interpretar a bancada

A série original tem seis rodadas após aquecimento. Cada rodada compara 200 mil consultas com deslocamentos de 257 a 384 e dois milhões de avaliações de um polinômio com gradiente e Hessiana. As ordens se alternam. O arquivo local preserva as seis linhas brutas. A mediana de uma coluna é a média dos dois valores centrais após ordenar os seis tempos.

$$\text{fator}=\frac{\operatorname{mediana}(t_{\rm referencia})}{\operatorname{mediana}(t_{\rm candidato})},\qquad
\text{redução em porcentagem}=100\left(1-\frac{1}{\text{fator}}\right).$$

Uma redução negativa indica que o candidato levou mais tempo. As razões das medianas não são medianas das razões. Se o relógio não resolver um intervalo, o campo relativo correspondente mostra `n/d`. As somas esperadas são `410628160` e `295104279.222656` no texto, com comparação do segundo valor em precisão completa antes da formatação.

### Qual caminho compensa para uma distância fixa?

A segunda série usa $F(x)=(5x+1)\bmod4096$. Para $k$ fixo no lote, o resultado ainda é afim. Partindo de $a_0=1$ e $b_0=0$, basta preparar

$$a_{j+1}=5a_j\bmod4096,\qquad b_{j+1}=(5b_j+1)\bmod4096.$$

O terceiro método calcula $(a_kx+b_k)\bmod4096$. Preparar os coeficientes custa $k$ iterações uma vez por lote. O método de salto usa um índice de ciclos de 32.770 bytes preparado na compilação. Ambos os custos de preparação ficam fora da comparação cronometrada. A fórmula afim só se aplica a esta família de transições, enquanto o índice atende qualquer permutação aceita pelo contrato finito.

Para cada uma das nove distâncias de 1 a 256 em potências de dois, a bancada testa 100 mil consultas por método em cada uma das seis ordens possíveis. O campo `primeiro_k_testado_com_salto_menor_em_5_de_6` mostra a primeira distância testada com mediana menor e pelo menos cinco vitórias contra o laço. A busca é discreta e não garante que todas as distâncias maiores favoreçam o salto.

A verificação compara os resultados do lote e também cada uma das 4.096 entradas com a composição afim nas nove distâncias. Confere 6.534 valores escalares de derivação em uma grade de 33 × 33 pontos. No teste de ida e volta de 1.000.000.000.001 passos, verifica as 4.096 entradas e exige recuperação exata.

## Medição de referência

A [execução 51966726376](https://github.com/Samuklvm/Axia/actions/runs/51966726376) avaliou o mesmo fonte nos quatro ambientes hospedados pelo GitHub. Os tempos são medianas em milissegundos. O fator compara o laço com o salto para distâncias variáveis. A redução compara o cálculo manual com o jato. A última coluna pertence ao teste separado das distâncias fixas.

| Alvo | Laço | Salto | Fator | Manual | Jato | Redução | Primeiro k testado com 5 ou 6 vitórias |
|---|---:|---:|---:|---:|---:|---:|---:|
| [linux-arm64](https://github.com/Samuklvm/Axia/actions/runs/51966726376/job/160672083607) | 307,1125 | 5,5890 | 54,95× | 63,6010 | 62,7620 | 1,32% | 16 |
| [linux-x64](https://github.com/Samuklvm/Axia/actions/runs/51966726376/job/160672084111) | 220,7440 | 2,6365 | 83,73× | 149,8790 | 89,3690 | 40,37% | 8 |
| [windows-arm64](https://github.com/Samuklvm/Axia/actions/runs/51966726376/job/160672084124) | 281,4750 | 6,7065 | 41,97× | 67,3915 | 70,9025 | -5,21% | 16 |
| [windows-x64](https://github.com/Samuklvm/Axia/actions/runs/51966726376/job/160672084076) | 505,4660 | 4,4095 | 114,63× | 168,6655 | 156,0520 | 7,48% | 8 |

As máquinas têm processadores e cargas distintos. Os dados permitem comparar dois métodos dentro de cada linha. Não isolam o efeito do sistema operacional ou da arquitetura. Uma diferença pequena em seis rodadas pode depender da variação de carga.

Para um único passo, o laço foi mais rápido que a consulta ao índice nas quatro máquinas. A partir de 8 ou 16 passos testados, o salto começou a ganhar de forma consistente nesta execução. O jato teve mediana 5,21% maior que a solução manual em Windows ARM64. Por isso os testes exigem igualdade de resultado e não exigem que um algoritmo sempre vença. O Core não contém uma tabela de decisões por modelo de CPU.

## Alcance e limites

Os testes cobrem programas de console do Core nos quatro alvos acima. As variantes x64 usam instruções escalares SSE2. As variantes ARM64 usam AArch64 de 64 bits em ordem de bytes little-endian. Sistemas com outra ABI, ambientes móveis e execução de 32 bits requerem adaptações próprias. O trabalho não porta a interface, os drivers, os sensores ou o treinamento do Mako Studio.

A validação de arquitetura mede execução e reprodutibilidade. O cronômetro não mede potência, energia, temperatura ou causas de limitação do processador. Resultados de uma máquina não selecionam automaticamente a estratégia de outra. Uma comparação de versões exige, de preferência, o mesmo ambiente, o mesmo programa, entradas iguais e várias execuções com ordem alternada.

O processo normal parte de um executável Axia. A [verificação histórica opcional](../../axia/origem/README.md) com o compilador anterior reproduziu os quatro compiladores. Ferramentas externas foram usadas em desenvolvimento para conferir codificações de instruções, sem integrar o pacote ou a compilação normal.

### Referências de plataforma

- [ABI ARM64 do Windows](https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions) e [formato PE](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).
- [Convenção de chamadas AAPCS64](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst) e [chamadas do Linux](https://man7.org/linux/man-pages/man2/syscall.2.html).
- [Ambientes hospedados no GitHub](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) e [especificação dos experimentos anteriores](../EXP-084-matematica-nativa/README.md).
