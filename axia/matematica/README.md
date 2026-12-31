# Matemática no Axia Core

O comando `audit` responde a duas perguntas sobre uma função finita. É possível recuperar a entrada pela saída? Quando a saída é ambígua, qual é o menor número **fixo** de bits adicionais que distingue todas as entradas?

Use o Core **0.26.0-dev** da árvore atual para todos os exemplos. A prévia 0.1.0 publicada anteriormente não reconhece os contratos com domínio.

## Experimente

Execute a partir da pasta `axia`. Em ARM64, troque `windows-x64` por `windows-arm64` ou `linux-x64` por `linux-arm64`. Use nomes de saída novos.

```powershell
$ax = ".\bin\windows-x64\axia.exe"
& $ax audit .\matematica\flutuacoes.ax
& $ax build .\matematica\flutuacoes.ax -o .\ensaio.exe
.\ensaio.exe
```

```sh
./bin/linux-x64/axia audit matematica/flutuacoes.ax
./bin/linux-x64/axia build matematica/flutuacoes.ax -o ensaio
./ensaio
```

O comando `audit` compila em memória e mostra os contratos sem rodar a função principal. Execute o programa gerado para realizar os experimentos. Os arquivos de referência concatenam essas duas saídas e omitem a mensagem de gravação do compilador.

| Programa | Pergunta | Saída esperada |
|---|---|---|
| [projecoes.ax](projecoes.ax) | Como acompanhar uma diferença entre colunas após cada alteração? | [projecoes.txt](projecoes.txt) |
| [incidencia.ax](incidencia.ax) | Como atualizar regiões, somar subconjuntos e restaurar os valores de uma grade? | [incidencia.txt](incidencia.txt) |
| [eco.ax](eco.ax) | Quanto do estado persiste quando vemos apenas uma faixa? | [eco.txt](eco.txt) |
| [memoria.ax](memoria.ax) | Qual registro guarda a informação depois de uma medição? | [memoria.txt](memoria.txt) |
| [ciclos.ax](ciclos.ax) | Uma transformação de três bits consegue limpar o dado e devolver os dois auxiliares? | [ciclos.txt](ciclos.txt) |
| [flutuacoes.ax](flutuacoes.ax) | Quanto pesam as trajetórias de produção negativa em uma caminhada de 12 passos? | [flutuacoes.txt](flutuacoes.txt) |
| [rotas.ax](rotas.ax) | Quando é possível saltar no tempo e restaurar a entrada? | [rotas.txt](rotas.txt) |
| [previsao.ax](previsao.ax) | Quanto do estado preciso guardar para prever tudo que será observado? | [previsao.txt](previsao.txt) |
| [energia.ax](energia.ax) | O saldo entre energia, trabalho e dissipação fecha a cada passo? | [energia.txt](energia.txt) |
| [matrizes.ax](matrizes.ax) | Dá para multiplicar diretamente pelos pesos compactados? | [matrizes.txt](matrizes.txt) |

Para escolher outro exemplo, troque `flutuacoes` pelo nome do programa nos comandos acima. Para `matrizes`, use o repositório completo e passe ao executável o argumento `../experimentos/EXP-002c-microkernel-nativo/resultados/run_04/model_params_v4.npz` a partir da pasta `axia`. O leitor verifica o arquivo de referência inteiro antes de ler as matrizes. O [EXP-084](https://github.com/Samuklvm/Axia/blob/main/experimentos/EXP-084-matematica-nativa/README.md) detalha as contas.

## Córtex Q16 e busca L1

O Core aceita o seguinte recorte do programa de índice L1. A [bancada](bancada_cortex.ax) e os [testes](../testes/cortex.ax) trazem exemplos mais completos.

```axia
fn principais() -> Unit @ cpu {
    let c = atrator.abrir(dll="axia_q16_v5.dll",parametros="run_04/model_params_v4.npz",mul=0);
    let x = carregar_features("exemplo_l1",n=512);
    let y = c.codificar_static(x);
    let p = c.preparar_indice_l1(y);
    let q = lista_obter(y,0);
    let ids = c.topk_l1_preparado(q,p,k=10);
    afirmar(ids==referencia_l1_bruta(q,y,k=10),"ordem incorreta");
    imprimir(unicos_indice_l1(p),bytes_indice_l1(p));
}
```

A saída é `384 57368`. A função `atrator.abrir` seleciona o único perfil disponível pelo nome da DLL, nome dos parâmetros e valor de `mul`. O Core usa constantes incorporadas, sem carregar a DLL nem buscar arquivos. As matrizes ternárias operam por soma e subtração. O programa completo também usa multiplicações, por exemplo na indexação. O sufixo `@ cpu` identifica o alvo de execução. O compilador rejeita rótulos de parâmetros desconhecidos ou trocados nas chamadas acima.

- `carregar_features` gera de 1 a 512 linhas sintéticas em Q16. A conversão de float32 para Q16 ocorre na entrada. `gerar_consultas(n=64,seed=2026,base=x)` também aceita sementes 42 e 75. O estado de cada fluxo já está inicializado. A saída contém cópias das linhas sorteadas, com reposição.
- `CortexQ16.codificar_static` recebe um vetor ou uma lista de vetores de 32 inteiros entre −32.768 e 32.768, representando valores de −0,5 a 0,5. Devolve o mesmo formato após oito passos do modelo. Use uma instância, como `c` acima.
- `preparar_indice_l1` cria uma cópia independente de até 1.048.576 vetores de 32 inteiros i32. `restaurar_indice_l1(p)` recupera as linhas codificadas com todas as repetições. `unicos_indice_l1` conta grupos e `bytes_indice_l1` conta o armazenamento do índice, incluindo as tabelas. As consultas ao mesmo índice devem ser sequenciais.
- Ambas as buscas usam IDs a partir de zero, distância em i64 e ordem crescente do ID em caso de empate. `k` deve estar entre 1 e o número de vetores. `==` e `!=` comparam os valores de duas listas de inteiros.
- `relatorio("pasta/saida.json",consultas=n)` grava um campo inteiro com o nome indicado, cria no máximo um nível de diretório e substitui o arquivo de saída. O Core omite os metadados do interpretador.

### Poda exata

Após preencher as `k` posições, o Core compara a soma das primeiras 16 diferenças absolutas com a distância do último vizinho da lista ordenada. O restante só pode aumentar essa soma. Em caso de igualdade, o candidato perde porque seu ID é maior. Um limite parcial descartado continua suficiente para descartar cópias posteriores do mesmo vetor. O limite para entrar na lista nunca aumenta.

O caminho especializado é automático em índices com pelo menos 16 linhas quando todas as coordenadas da base e da consulta estão entre −67.108.864 e 67.108.863, inclusive. A maior soma nessa faixa é 4.294.967.264, que cabe em um inteiro **sem sinal** de 32 bits. Os demais casos continuam aceitando toda a faixa i32 e usam 64 bits para a soma. O índice mantém seu tamanho original. O plano continua sendo 0 ou 1.

```ax
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let base: Lista[Lista[Inteiro]] = [];
    para i em intervalo(0,16) { lista_adicionar(base,intervalo(i,i+32)); }
    let p = c.preparar_indice_l1(base);
    let v = perfil_l1(lista_obter(base,0),p,1,plano_l1(p));
    afirmar(v==[16,15,272,0],"perfil L1");
}
```

`perfil_l1(q,p,k,plano)` devolve uma lista de `k+3` inteiros. Nas três primeiras posições ficam o número de vetores avaliados, o número de cortes e o número de diferenças calculadas. As demais posições trazem os mesmos IDs de `topk_l1_via`. Um vetor recuperado pelo plano de grupos conta apenas na primeira avaliação. Para medir o lote, continue usando `topk_l1_lote_em` com a área de trabalho já preparada.

Veja os [casos de fronteira](../testes/poda.ax) e a [contagem na bancada](bancada_poda.ax).

### Plano de busca L1

Passe uma amostra de consultas anteriores e o número previsto de lotes de tamanho semelhante. O Core escolhe uma estratégia local. O exemplo usa as primeiras 16 consultas para preparar o plano e depois busca os próximos conjuntos de vizinhos. A primeira linha vizinha coincide com a consulta. As duas adjacentes empatam e vence a de menor ID.

```ax
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let base: Lista[Lista[Inteiro]] = [];
    let anteriores: Lista[Lista[Inteiro]] = [];
    para i em intervalo(0,128) { lista_adicionar(base,intervalo(i,i+32)); }
    para i em intervalo(0,16) { lista_adicionar(anteriores,intervalo(i,i+32)); }
    let p = c.preparar_indice_l1(base);
    let d: PlanoL1 = preparar_plano_l1(p,anteriores,k=2,lotes=32);
    let ids = intervalo(0,32);
    let area = intervalo(0,trabalho_l1(2));
    para lote em intervalo(0,32) {
        let qs: Lista[Lista[Inteiro]] = [];
        para i em intervalo(0,16) {
            let x = 16+lote+i;
            lista_adicionar(qs,intervalo(x,x+32));
        }
        afirmar(topk_l1_lote_em(qs,d,2,ids,area)==16,"buscas");
        afirmar(lista_obter(ids,0)==16+lote && lista_obter(ids,1)==15+lote,"IDs");
    }
    imprimir(lista_obter(perfil_plano_l1(d),0),recuos_plano_l1(d));
}
```

`preparar_plano_l1(indice, amostra, k, lotes)` pede uma amostra não vazia, k válido para o índice e de 1 a 1.000.000 de lotes. A contagem é uma estimativa de uso e não limita as chamadas. O plano conserva o índice e o k. O lote continua aceitando outras quantidades de consultas com as listas de saída e trabalho correspondentes. Se a distribuição mudar, use o fluxo abaixo ou prepare outro plano com uma amostra atualizada. Use o índice diretamente quando não houver histórico.

`perfil_plano_l1(d)` devolve sete inteiros. Os dois primeiros são a escolha e a alternativa sondada. O modo 0 indica padrão, 1 indica blocos contíguos, 2 indica colunas e 3 indica filtro de bytes. Seguem a quantidade de consultas distintas na amostra limitada, o dobro das medianas de oito buscas padrão e alternativas em µs, o tempo interno de preparação em µs e os bytes solicitados durante o preparo. Medianas zeradas indicam que não houve comparação válida. Um relógio inválido no preparo retorna tempo −1 e mantém o padrão.

`recuos_plano_l1(d)` conta quantas buscas do último lote usaram o padrão depois de três buscas consecutivas sem descartes. As respostas reutilizadas não entram na contagem. O valor recomeça em zero a cada chamada. O plano e o índice compartilham áreas temporárias e devem ser usados em sequência. O [experimento](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-097-plano) descreve a regra de escolha e os custos.

### Fluxo de busca L1

Use `acompanhar_plano_l1(d)` quando a amostra inicial puder envelhecer. No exemplo, a amostra contém uma única consulta repetida. Depois chegam seis lotes de consultas distintas. Cada linha impressa mostra o lote, a estratégia usada no início, a decisão para o próximo lote e o total de comparações cronometradas. O relógio local influencia as decisões. Os IDs esperados são os mesmos em qualquer modo.

```ax
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let base: Lista[Lista[Inteiro]] = [];
    para i em intervalo(0,512) {
        let x = 10000*(i/32)+i%32;
        lista_adicionar(base,intervalo(x,x+32));
    }
    let indice = c.preparar_indice_l1(base);
    let q = lista_obter(base,0);
    let d = preparar_plano_l1(indice,[q,q,q,q,q,q,q,q],k=1,lotes=6);
    let f: FluxoL1 = acompanhar_plano_l1(d);
    let ids = intervalo(0,16);
    let area = intervalo(0,trabalho_l1(1));
    para r em intervalo(1,7) {
        let lote: Lista[Lista[Inteiro]] = [];
        para i em intervalo(0,16) { lista_adicionar(lote,lista_obter(base,32*i+r)); }
        afirmar(topk_l1_lote_em(lote,f,1,ids,area)==16,"buscas");
        para i em intervalo(0,16) { afirmar(lista_obter(ids,i)==32*i+r,"ID"); }
        let v = perfil_fluxo_l1(f);
        imprimir(r,lista_obter(v,15),lista_obter(v,0),lista_obter(v,6));
    }
}
```

O fluxo copia a decisão do plano e conserva o mesmo índice e k. Use os objetos em sequência, pois eles compartilham áreas temporárias. O fluxo pode preparar estruturas auxiliares mesmo quando o plano inicial ficou no padrão. A chamada de busca usa as listas exatas de saída e de trabalho da [API em lote](#consultas-em-lote) e confere que o cursor de alocação não mudou. Consultar o perfil aloca uma lista nova. O estado dura enquanto o processo estiver em execução.

`perfil_fluxo_l1(f)` devolve 17 inteiros. Os modos são 0 para o padrão, 1 para blocos consecutivos, 2 para colunas e 3 para filtro.

| Posição | Leitura |
|---|---|
| 0 e 1 | Modo persistente seguinte e buscas redirecionadas ao padrão no último lote. |
| 2 a 5 | Perdas, candidato pendente, número de apoios e lotes elegíveis restantes até poder comparar de novo. |
| 6 e 7 | Comparações completas cronometradas e trocas persistentes acumuladas. As comparações curtas têm contador próprio. |
| 8 a 10 | Dobro das medianas em µs por oito buscas, padrão e alternativa, e vitórias da alternativa em quatro pares. Zeros quando não houve medição válida no lote. |
| 11 e 12 | Bytes adicionais solicitados e sinal do lote. −1 indica perda do modo ativo, 0 ausência de indicação positiva. |
| 13 a 16 | Estratégia lembrada, lotes favoráveis consecutivos até dois, modo usado no início e descartes na primeira sondagem de retomada. −2 significa que não houve essa sondagem e −1 indica filtro inaplicável. |

O [EXP-098](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-098-fluxo) detalha os limiares e os custos. Em cargas estáveis com um bom plano, o trabalho adicional pode consumir mais tempo que a economia obtida.

### Retomada da busca por blocos

`contar_descartes_l1(consulta, blocos, k)` calcula o mesmo número da posição 2 de `perfil_blocos_l1`, sem ordenar os sobreviventes. O resultado vale para a regra do diretório atual. Zero é válido, inclusive se o diretório estiver inativo ou k for maior que 32. O exemplo monta três grupos. Os 32 IDs do meio coincidem com a consulta e os dois outros grupos ficam de fora.

```ax
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let base: Lista[Lista[Inteiro]] = [];
    para x em [0,100,200] {
        para i em intervalo(0,32) { lista_adicionar(base,intervalo(x,x+32)); }
    }
    let b = preparar_blocos_l1(c.preparar_indice_l1(base));
    let q = intervalo(100,132);
    afirmar(contar_descartes_l1(q,b,k=10)==64,"cortes");
    afirmar(topk_l1_blocos(q,b,k=10)==intervalo(32,42),"IDs");
    imprimir("AXIA-OK");
}
```

A chamada avulsa solicita 128 bytes temporários na arena. Dentro de `FluxoL1` a sondagem reaproveita a memória do fluxo. As chamadas compartilham o diretório e devem ser sequenciais.

Quando o fluxo usa provisoriamente a mesma estratégia de blocos em dois lotes elegíveis consecutivos e nenhum deles recua, ele testa quatro duplas de consultas. São oito buscas por via. A alternativa precisa de três vitórias ou mais e mediana pelo menos 25% menor. Se houver empate na decisão, margem insuficiente ou duração inválida, a Axia repete a comparação completa. O filtro e uma alternativa nova usam a comparação completa desde o início.

`perfil_retomada_l1(f)` devolve seis inteiros. O primeiro é o modo de blocos com um apoio provisório sem recuo pendente, ou zero. Depois vêm os totais de testes curtos e de aprovações curtas. Os três últimos números são o dobro das medianas em µs por dupla nas vias padrão e alternativa e a contagem de vitórias da alternativa. Os três ficam zerados se o lote não produziu um teste curto válido. Consulte os contadores para diferenciar uma falha de relógio de uma medição dispensada.

Veja [método e limites do EXP-099](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-099-retomada).

<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

**[EXP-113 · Core 0.26.0-dev · Listas, probabilidades e memória do compilador](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-113-listas#axia-pt)** · [EXP-114](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-114-softmax#axia-pt) · [EXP-115](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-115-origem#axia-pt)

Uma lista de 4.092 inteiros cresceu sem copiar os dados no teste isolado, com 49,74% menos bytes na arena. Duas listas intercaladas não tiveram ganho. O Core também passou a calcular softmax e a soma logarítmica de exponenciais e a guardar o caminho do arquivo uma vez por leitura.

`softmax_f64(v)` devolve as probabilidades na ordem da entrada. `soma_log_exp_f64(v)` calcula o logaritmo natural da soma das exponenciais. As duas funções exigem uma lista não vazia de reais finitos. A referência decimal cobriu 347 vetores e 3.180 probabilidades. Os limites medidos são específicos desses casos.

**[EXP-109 · Core 0.25.0-dev · Soma exata de valores f64 e recursão terminal direta](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-109-soma#axia-pt)** · [EXP-110](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-110-literais#axia-pt) · [EXP-111](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-111-utf16#axia-pt) · [EXP-112](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-112-cauda#axia-pt)

A soma de `2^53, 1, 1, −2^53` agora pode devolver 2 mesmo quando as unidades se perderiam nas somas intermediárias. A nova operação passou em 5.155 casos com referência racional. O compilador também reutiliza o quadro de pilha na recursão terminal direta, junta textos com uma cópia final e reserva o espaço exato de caminhos UTF-16 no Windows.

`soma_f64(v)` recebe uma lista de reais finitos e arredonda o total uma vez, com desempate para o par. `partes_soma_f64(v)` devolve o sinal e 71 dígitos de 30 bits em ordem crescente de peso, com unidade 2⁻¹⁰⁷⁴. Essa representação conserva o total mesmo quando a saída escalar excederia a faixa. `bits_f64` e `f64_de_bits` preservam a representação. `juntar_textos` concatena uma lista de textos sem separador.

**[EXP-107 · Core 0.24.0-dev · Ordenação completa e preparo do filtro L1](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-107-ordem#axia-pt)** · [EXP-108](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-108-filtro#axia-pt)

Em 4.096 linhas permutadas, a consulta com todos os IDs levou de 83,65% a 94,69% menos tempo que na 0.23 nos quatro sistemas testados. A estimativa depende da ordem de entrada. As três rodadas incluem as regressões em listas curtas e quase ordenadas.

Quando k = n e n ≥ 256, a Axia pode ordenar por até cinco bytes da distância. A inserção SIMD continua disponível para dados i27. A ordem dos empates segue os IDs crescentes. O filtro aproveita os vetores distintos e reutiliza o espaço dos códigos para testar extremos.

**[EXP-105 · Core 0.23.0-dev · Reuso de consultas desde o primeiro lote](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-105-arranque#axia-pt)** · [EXP-106](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-106-lotes)

Em 1.024 consultas diferentes com quatro assinaturas recorrentes, o seletor reduziu as buscas de 68 para 4 em lotes de 64. Em 61 lotes com colisões, a reserva reduziu as buscas de 55 para 17 por lote com a mesma área de trabalho. As duas reduções dependem dos dados.

Em lotes de 16 a 127 consultas, se o primeiro grupo de oito deixar o seletor com um único voto, a Axia confere as oito últimas. Antecipar o reuso exige pelo menos cinco consultas distintas entre as oito primeiras e até quatro triplas. Só antecipa o uso se todas as triplas da cauda já apareceram na primeira janela. A decisão pode errar sobre o miolo. A resposta ainda exige igualdade da assinatura inteira.

**[EXP-104 · Core 0.22.0-dev · Quando a repetição engana o seletor L1](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-104-sonda#axia-pt)**

No teste de colisão com 1.024 consultas, a Axia evitou construir um mapa que não teria nenhum acerto. Quando quatro assinaturas se repetiram, manteve as 68 buscas em lotes de 64 e as 19 em chamadas individuais. A nova sonda usa os mesmos 64 bytes. Outra distribuição ainda pode induzir uma escolha cara.

O sétimo campo do perfil indica a primeira linha interna. Se houver uma segunda, o seletor usa também a próxima, voltando ao início do intervalo interno quando necessário. Cinco triplas distintas já vetam a janela de oito. As posições restantes contam para a janela, sem novas sondagens. Só uma assinatura completa igual autoriza o reaproveitamento.

**[EXP-103 · Core 0.21.0-dev · Quando usar assinaturas L1](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-103-selecao#axia-pt)**

Em dois fluxos de 1.024 consultas, as primeiras 64 são iguais. Quando o reuso continua, o seletor da Axia faz 68 buscas completas. Quando termina, mantém o plano fixo e evita construir o mapa. O seletor é opcional. Uma previsão ruim pode aumentar o tempo, mas a fila só entrega IDs após conferir a chave exata.

Conserve o seletor entre chamadas sequenciais ao mesmo plano. O retorno é o número de buscas. O perfil contém bytes extras, mapa pronto, votos, via do último lote não vazio (0 plano, 1 assinaturas), buscas nele, pausa restante e índice da testemunha interna (ignorado com até duas linhas distintas). Cada instância reserva 1.728 + 32k bytes, inclusive antes de montar o mapa. Lote vazio preserva o estado. O custo do primeiro mapeamento é O(32u) para u linhas distintas.

`preparar_seletor_l1` / `prepare_l1_selector` · `perfil_seletor_l1` / `l1_selector_profile` · [PT](../testes/seletor.ax) · [EN](../testes/selector.ax)

### Assinaturas exatas para buscas L1

**Revisão 2 do compilador** · Os exemplos de assinaturas em português e inglês geram o mesmo binário em cada um dos quatro destinos. O laço direto com `range` dispensa a lista intermediária. [PT](../testes/assinaturas_pt.ax) · [EN](../testes/signatures.ax)

A preparação custa O(32u) para u linhas distintas. A instância reserva 1.488 + 32k bytes além do plano. O lote retorna o número de buscas. O perfil descreve, em ordem, bytes adicionais, dimensões, grupos, eixos agrupados, vagas ocupadas, acertos, buscas, trocas e desvios. As quatro últimas contagens valem para o lote mais recente. A chamada de coordenadas cria uma lista e mantém a fila. A nova via é opcional. Cada assinatura inédita ainda exige uma busca. O preparo percorre os vetores distintos e pode custar mais que a economia.

[PT](../testes/assinaturas.ax) · [EN](../testes/signatures.ax) · [EXP-102](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-102-assinaturas#axia-pt)

<a id="axia-en"></a>

**[EXP-113 · Core 0.26.0-dev · Lists, probabilities and compiler memory](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-113-listas#axia-en)** · [EXP-114](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-114-softmax#axia-en) · [EXP-115](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-115-origem#axia-en)

A list of 4,092 integers grew without copying its elements in the isolated test and used 49.74% fewer arena bytes. Two interleaved lists saw no improvement. The Core also adds softmax and log-sum-exp and stores the source path once per file read.

`softmax_f64(v)` returns probabilities in input order. `logsumexp_f64(v)` computes the natural logarithm of the sum of exponentials. Both require a nonempty list of finite f64 values. The decimal reference covered 347 vectors and 3,180 probabilities. The measured error bounds apply to those cases.

**[EXP-109 · Core 0.25.0-dev · Exact f64 sums and direct tail recursion](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-109-soma#axia-en)** · [EXP-110](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-110-literais#axia-en) · [EXP-111](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-111-utf16#axia-en) · [EXP-112](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-112-cauda#axia-en)

The new sum of `2^53, 1, 1, −2^53` returns 2 even when intermediate rounding would lose both units. It passed 5,155 tests against rational arithmetic. The compiler also reuses the stack frame for direct tail recursion, joins strings in a single final copy and sizes UTF-16 path buffers precisely on Windows.

`sum_f64(v)` sums finite f64 inputs with one final rounding to nearest, ties to even. `f64_sum_parts(v)` returns the sign and 71 base-2³⁰ digits, least significant first, in units of 2⁻¹⁰⁷⁴. This preserves the exact total even if the scalar result would overflow. `f64_bits` and `f64_from_bits` preserve the bit pattern. `join_texts` concatenates a list of strings without a separator.

**[EXP-107 · Core 0.24.0-dev · Full ranking and L1 filter preparation](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-107-ordem#axia-en)** · [EXP-108](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-108-filtro#axia-en)

With 4,096 permuted rows, returning every ID took 83.65% to 94.69% less time than in 0.23 across the four systems. Input order matters. The three runs include regressions on short and nearly sorted lists.

For k = n and n ≥ 256, Axia can sort by up to five bytes of each distance. SIMD insertion remains available for i27 data. Ties follow ascending IDs. Filter preparation processes distinct vectors and uses the code buffer to check extrema.

**[EXP-105 · Core 0.23.0-dev · Reusing results from the first batch](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-105-arranque#axia-en)** · [EXP-106](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-106-lotes)

For 1,024 distinct queries with four recurring signatures, the selector cut searches from 68 to 4 in batches of 64. In 61 collision cases, a secondary table cut searches from 55 to 17 per batch using the same workspace. Both reductions depend on the data.

In batches of 16 to 127, Axia checks the last eight queries only if the first window leaves the selector with one vote. Early reuse requires at least five distinct queries and at most four triples in the first eight. Early reuse requires every tail triple to occur in the first window. The middle can still mislead the selector. Returning IDs requires an exact match of the full signature.

**[EXP-104 · Core 0.22.0-dev · When repetition misleads the L1 selector](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-104-sonda#axia-en)**

Across 1,024 queries in the collision test, Axia skipped a map that would have produced zero hits. With four recurring signatures it retained 68 searches in batches of 64 and 19 in single calls. The probe still uses 64 bytes. Other distributions can still trigger costly decisions.

Profile field seven gives the first interior row. Where available the next interior row is also used, wrapping within the interior. Five distinct triples reject an eight-sample window. Remaining slots advance the window without more probes. Only full signature equality permits reuse.

**[EXP-103 · Core 0.21.0-dev · When to use L1 signatures](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-103-selecao#axia-en)**

Two streams of 1,024 queries share their first 64 inputs. When reuse continues, the Axia selector performs 68 full searches. When it ends, the selector keeps the fixed plan and skips the map. This is opt-in. A bad forecast can cost time. The cache only returns IDs after checking the exact key.

Keep the selector across sequential calls on one plan. The call returns search count. The profile lists extra bytes, map ready, votes, last nonempty path (0 plan, 1 signatures), its searches, remaining pause and interior witness index (ignored for at most two distinct rows). Each instance reserves 1,728 + 32k bytes up front. Empty batches preserve state. First map construction costs O(32u) for u distinct rows.

`preparar_seletor_l1` / `prepare_l1_selector` · `perfil_seletor_l1` / `l1_selector_profile` · [PT](../testes/seletor.ax) · [EN](../testes/selector.ax)

### Exact signatures for L1 search

**Compiler revision 2** · The Portuguese and English signature examples produce identical binaries on each of the four targets. A direct loop over `range` no longer builds a temporary list. [PT](../testes/assinaturas_pt.ax) · [EN](../testes/signatures.ax)

Setup costs O(32u) for u distinct rows. The instance uses 1,488 + 32k bytes beyond the plan. The batch call returns the search count. Profile fields are extra bytes, dimensions, groups, grouped axes, occupied slots, hits, searches, evictions and protected replacements. The last four counts cover the latest batch. Reading coordinates creates a list without changing the queue. This path is opt-in. Every new signature still needs a search. Scanning the distinct vectors during setup can cost more than reuse saves.

[PT](../testes/assinaturas.ax) · [EN](../testes/signatures.ax) · [EXP-102](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-102-assinaturas#axia-en)

<a id="axia-zh"></a>

**[EXP-113 · Core 0.26.0-dev · 列表、概率与编译器内存](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-113-listas#axia-zh)** · [EXP-114](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-114-softmax#axia-zh) · [EXP-115](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-115-origem#axia-zh)

在单独测试中，含 4,092 个整数的列表扩容时无需复制元素，内存区预留字节数减少 49.74%。两个交错扩容的列表没有节省。Core 还新增了 softmax 和对数指数和计算，并将源文件路径改为每次读取只存一次。

`softmax_f64(v)` 按输入顺序返回概率。`logsumexp_f64(v)` 计算指数和的自然对数。两者均要求非空的有限浮点数列表。十进制参考覆盖 347 个向量和 3,180 个概率，测得的误差范围仅适用于这些用例。

**[EXP-109 · Core 0.25.0-dev · f64 精确求和与直接尾递归](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-109-soma#axia-zh)** · [EXP-110](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-110-literais#axia-zh) · [EXP-111](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-111-utf16#axia-zh) · [EXP-112](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-112-cauda#axia-zh)

对 `2^53, 1, 1, −2^53` 求和时，即使逐步舍入会丢掉两个 1，新函数仍返回 2。5,155 个测试用例均通过了有理数参考验证。编译器还会为直接尾递归复用栈帧，一次性合并文本片段，并在 Windows 上精确计算 UTF-16 路径缓冲区大小。

`sum_f64(v)` 仅在有限输入求和结束后舍入一次，取最近值，遇到中点取偶数。`f64_sum_parts(v)` 返回符号和 71 个 30 位数位，低位在前，单位为 2⁻¹⁰⁷⁴。标量结果溢出时仍可获得精确总和。`f64_bits` 和 `f64_from_bits` 保留位模式。`join_texts` 无分隔符地拼接文本列表。

**[EXP-107 · Core 0.24.0-dev · 完整排序与 L1 过滤器预处理](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-107-ordem#axia-zh)** · [EXP-108](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-108-filtro#axia-zh)

在四个测试系统上，针对 4,096 行打乱顺序的数据，返回所有 ID 的时间比 0.23 版缩短了 83.65% 至 94.69%。性能取决于输入顺序。三轮报告保留了短列表和接近有序列表上的性能回退。

当 k = n 且 n ≥ 256 时，Axia 可按距离的最多五个字节进行排序。i27 数据仍可使用 SIMD 插入排序。距离相同时按 ID 升序排列。过滤器仅对不同向量编码，并复用编码区来检查极值。

**[EXP-105 · Core 0.23.0-dev · 从首批查询开始复用结果](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-105-arranque#axia-zh)** · [EXP-106](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-106-lotes)

在四种签名反复出现的 1,024 个不同查询中，每批 64 条时，选择器将搜索次数从 68 次降至 4 次。在 61 组冲突测试中，备用表将每批搜索次数从 55 次降至 17 次，工作区大小不变。两项收益均取决于数据。

对于 16 至 127 条查询的批次，只有首窗口投票后恰好累计一票，Axia 才检查最后八条。提前复用要求前八条中至少有五个不同查询，三元组不超过四种，且尾部所有三元组均在首窗口中出现。中间部分可能导致误判。返回结果仍需完整签名精确匹配。

**[EXP-104 · Core 0.22.0-dev · 重复信号何时会误导 L1 选择器](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-104-sonda#axia-zh)**

在 1,024 次查询的碰撞测试中，Axia 避免了构建零命中的映射。四种签名重复时，每批 64 条仍只需搜索 68 次，逐条调用则为 19 次。探测区仍占 64 字节。其他分布仍可能导致代价较高的决策。

状态第七项表示第一条内部参考行。有第二条时，按内部行的循环顺序选取下一条。八个样本中出现五种三元组即可否决该窗口。剩余位置继续计数，无需探测。仅完整签名相同才会复用。

**[EXP-103 · Core 0.21.0-dev · 何时使用 L1 签名](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-103-selecao#axia-zh)**

两组各 1,024 条查询的前 64 条相同。若复用持续，Axia 选择器只做 68 次完整搜索。若复用停止，选择器沿用固定方案，不构建映射。该功能可选。预测错误可能增加耗时，缓存仅在完整键精确匹配后才返回 ID。

同一方案的连续调用应复用同一选择器。返回值为搜索次数。状态依次为额外字节、映射就绪标志、票数、最近非空批次路径（0 固定，1 签名）、搜索次数、剩余暂停批数、内部参考行下标（不同的行不超过两行时忽略）。每个实例预留 1,728 + 32k 字节。空批次保持状态。首次映射复杂度为 O(32u)，u 为不同的行数。

`preparar_seletor_l1` / `prepare_l1_selector` · `perfil_seletor_l1` / `l1_selector_profile` · [PT](../testes/seletor.ax) · [EN](../testes/selector.ax)

### L1 检索的精确签名

**编译器修订版 2** · 葡萄牙语和英语签名示例在四个目标平台上分别生成完全相同的二进制文件。直接遍历 `range` 时无需创建临时列表。 [PT](../testes/assinaturas_pt.ax) · [EN](../testes/signatures.ax)

准备成本为 O(32u)，u 为不同的行数。除计划外需 1,488 + 32k 字节。 批处理返回搜索次数。状态字段依次为额外字节数、维数、组数、分组轴数、已用槽位、命中、搜索、替换及受保护替换。最后四项只统计最近一批。读取坐标创建新列表，队列保持不变。 这条路径按需启用。每个新签名仍需一次搜索。准备阶段需要扫描所有不同的向量，开销可能超过复用所节省的时间。

[PT](../testes/assinaturas.ax) · [EN](../testes/signatures.ax) · [EXP-102](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-102-assinaturas#axia-zh)

<a id="axia-ja"></a>

**[EXP-113 · Core 0.26.0-dev · リスト、確率とコンパイラのメモリ](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-113-listas#axia-ja)** · [EXP-114](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-114-softmax#axia-ja) · [EXP-115](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-115-origem#axia-ja)

整数 4,092 個のリストを単独で拡張した試験では、要素をコピーせずに済み、アリーナの確保量が 49.74% 減りました。二つのリストを交互に拡張した場合は変わりませんでした。softmax と指数和の対数を計算する関数が加わり、ソースのパスは読み込みごとに一度だけ記録されます。

`softmax_f64(v)` は入力順に確率を返します。`logsumexp_f64(v)` は指数和の自然対数を求めます。どちらも有限な実数を含む空でないリストを受け取ります。十進演算で 347 ベクトルと 3,180 個の確率を照合しました。測定した誤差はこれらの例に限られます。

**[EXP-109 · Core 0.25.0-dev · f64 の正確な総和と直接末尾再帰](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-109-soma#axia-ja)** · [EXP-110](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-110-literais#axia-ja) · [EXP-111](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-111-utf16#axia-ja) · [EXP-112](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-112-cauda#axia-ja)

`2^53, 1, 1, −2^53` の合計は、途中の丸めで二つの 1 が消える場合でも新しい関数では 2 になります。有理数を使った 5,155 件の照合に合格しました。直接末尾再帰ではスタックフレームを再利用し、文字列の断片は最後にまとめてコピーします。Windows では UTF-16 パスの必要な容量を計算します。

`sum_f64(v)` は有限な値を加算し、最後に 1 回だけ最近接偶数丸めを行います。`f64_sum_parts(v)` は符号と 30 ビットの桁を下位から 71 個返します。単位は 2⁻¹⁰⁷⁴ で、スカラーの範囲を超えた総和も保持します。`f64_bits` と `f64_from_bits` はビット列を保ちます。`join_texts` は区切りなしで文字列を連結します。

**[EXP-107 · Core 0.24.0-dev · 全件の順位付けと L1 フィルターの準備](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-107-ordem#axia-ja)** · [EXP-108](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-108-filtro#axia-ja)

順序を入れ替えた 4,096 行で全 ID を返す時間が、4 環境で 0.23 版より 83.65%～94.69% 短縮されました。効果は入力順に依存します。短い列やほぼ整列済みの列で遅くなった結果も 3 回の記録に含めています。

k = n かつ n ≥ 256 の場合、距離の最大 5 バイトを使って整列できます。i27 データには SIMD 挿入ソートも使います。同距離の ID は昇順です。フィルターの準備では異なるベクトルごとに符号を計算し、符号用の領域を極値の確認に再利用します。

**[EXP-105 · Core 0.23.0-dev · 最初のバッチから検索結果を再利用](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-105-arranque#axia-ja)** · [EXP-106](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-106-lotes)

4 種類のシグネチャが繰り返される 1,024 件の異なるクエリを 64 件ずつ処理すると、検索回数は 68 回から 4 回に減りました。衝突が起きる 61 ケースでは、作業領域を増やさずに予備表でバッチあたりの検索を 55 回から 17 回に減らしました。効果はデータに依存します。

16～127 件のバッチでは、先頭の窓を判定した後に累計が 1 票の場合に限り、末尾 8 件を確認します。早期の再利用には先頭 8 件の異なるクエリが 5 件以上、三つ組が 4 種類以下で、末尾の三つ組がすべて先頭に現れることが必要です。中央のデータによっては予測が外れます。ID を返すにはシグネチャ全体の一致が必要です。

**[EXP-104 · Core 0.22.0-dev · 反復が L1 選択器を誤らせるとき](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-104-sonda#axia-ja)**

1,024 件の衝突テストで、ヒットが一度もない写像の構築を回避しました。4 種のシグネチャが繰り返される場合、探索は 64 件ずつで 68 回、個別呼び出しで 19 回を維持しました。検査領域は従来どおり 64 バイトです。別の分布では高コストの判断が残ります。

プロファイルの第 7 項目は最初の内部行です。内部行が複数なら次の行も循環順で調べます。8 件中 5 種の三つ組で不採用が確定し、残りは位置だけを進めます。再利用には完全なシグネチャの一致が必要です。

**[EXP-103 · Core 0.21.0-dev · L1 シグネチャを使う条件](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-103-selecao#axia-ja)**

各 1,024 件の二つの列で先頭 64 件は同じです。再利用が続く場合、Axia の選択器は 68 回の完全探索を行います。再利用が止まる場合は固定方式を保ち、写像を作りません。この機能は任意です。予測の誤りは時間を増やし得ますが、ID を返す前にキャッシュで完全なキーを照合します。

同じプランの逐次呼び出しでは選択器を保持します。戻り値は探索数です。プロファイルは追加バイト数、写像の準備状態、票数、直近の非空バッチの方式（0 固定、1 シグネチャ）、探索数、残り休止回数、内部参照行の添字（異なる行が 2 以下なら無視）です。最初に 1,728 + 32k バイトを確保します。空バッチは状態を保持します。異なる行数を u とすると最初の写像構築は O(32u) です。

`preparar_seletor_l1` / `prepare_l1_selector` · `perfil_seletor_l1` / `l1_selector_profile` · [PT](../testes/seletor.ax) · [EN](../testes/selector.ax)

### L1 検索の厳密なシグネチャ

**コンパイラ改訂 2** · 署名のポルトガル語版と英語版の例から各ターゲットで同一のバイナリが得られます。`range` を直接反復する際に一時リストを作りません。 [PT](../testes/assinaturas_pt.ax) · [EN](../testes/signatures.ax)

準備は異なる行数 u に対して O(32u) です。プラン以外に 1,488 + 32k バイトを使います。 バッチ関数は探索回数を返します。プロファイルは追加バイト数、次元、グループ数、まとめた軸数、使用枠、ヒット、探索、置換、保護による置換の順です。末尾 4 件は直近のバッチの値です。座標の取得は新しいリストを作り、キューを変更しません。 この方式は任意で選べます。新しいシグネチャごとに探索が必要です。準備時に異なるベクトルを走査するため、節約時間を上回る場合があります。

[PT](../testes/assinaturas.ax) · [EN](../testes/signatures.ax) · [EXP-102](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-102-assinaturas#axia-ja)

| Axia PT | Axia EN |
|---|---|
| `AssinaturasL1` | `L1Signatures` |
| `preparar_assinaturas_l1(plano)` | `prepare_l1_signatures(plan)` |
| `coordenadas_l1(q,a)` | `l1_coordinates(q,a)` |
| `topk_l1_lote_em(qs,a,k,ids,area)` | `l1_batch_topk_into(qs,a,k,ids,work)` |
| `perfil_assinaturas_l1(a)` | `l1_signature_profile(a)` |

### Seleção automática do cache L1

Use esta opção se os lotes alternam entre consultas internas e regiões externas repetidas. Para índices com até oito vetores distintos, a caixa já fica pronta na preparação. Nos demais, só oito vetores igualmente espaçados entram na primeira estimativa.

```axia
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let a = intervalo(0,32);
    let b = intervalo(10,42);
    let p = c.preparar_indice_l1([a,b,a]);
    let d = preparar_plano_l1(p,[a],k=2,lotes=24);
    let h: CacheL1 = preparar_cache_l1(d);
    let ids = intervalo(0,24);
    let area = intervalo(0,trabalho_l1(2));
    let lote: Lista[Lista[Inteiro]] = [];
    para i em intervalo(0,12) { lista_adicionar(lote,intervalo(100+i,132+i)); }
    afirmar(topk_l1_lote_em(lote,h,2,ids,area)==1,"primeira busca");
    afirmar(topk_l1_lote_em(lote,h,2,ids,area)==0,"resposta mantida");
    afirmar(perfil_cache_l1(h)==[3040,1,1,11,0,1,0],"perfil");
}
```

A lista devolvida por `perfil_cache_l1` descreve a instância e a última chamada.

| Posição | Significado |
|---:|---|
| 0 | Bytes adicionais reservados, `2976 + 32*k`, sem contar índice, plano original, saída e área de trabalho. |
| 1 | Caixa completa disponível (1) ou estimativa (0). |
| 2 | Via regional (1) ou plano direto (0). |
| 3 | Pontos da última sondagem, de 0 a 11. A contagem é refeita após completar a caixa. |
| 4 | Buscas executadas. O plano direto também reaproveita consultas idênticas. |
| 5 | Respostas guardadas, de 0 a 4. |
| 6 | Lotes não vazios que ainda podem ser pulados. |

Em lotes com menos de 12 consultas, o plano direto é usado. Nos outros, o Core examina as seis primeiras e as seis últimas consultas. Cada projeção que se repete vale um ponto quando a consulta difere da anterior com essa mesma projeção. Com pelo menos quatro pontos, completa a caixa se necessário, repete a sondagem nesse caso e exige o mesmo limiar para usar a fila com proteção de retorno.

Menos de 1/8 de acertos na via regional inicia uma pausa de três lotes. Uma pontuação maior que a do lote que provocou a pausa pode encurtá-la. Um lote vazio mantém as entradas e a pausa. Cada instância mantém estado próprio. Use uma instância por fluxo e não a compartilhe entre chamadas simultâneas. A sondagem pode perder oportunidades no meio do lote. Ela não autoriza servir uma resposta com limites incompletos.

### Busca L1 por regiões

Quando várias consultas diferentes ultrapassam os mesmos limites do índice, pode ser útil guardar quatro classificações entre lotes. A projeção de cada coordenada no intervalo mínimo e máximo da base produz a chave completa. Se a chave coincide, a ordem de todos os IDs coincide, inclusive nos empates. A distância absoluta até cada vizinho pode mudar.

```axia
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let a = intervalo(0,32);
    let b = intervalo(50,82);
    let p = c.preparar_indice_l1([a,b,a]);
    let d = preparar_plano_l1(p,[a],k=2,lotes=1);
    let r: RegioesL1 = preparar_regioes_l1(d,verdadeiro);
    let qs = [intervalo(90,122),intervalo(120,152),a];
    let ids = intervalo(0,6);
    let area = intervalo(0,trabalho_l1(2));
    afirmar(topk_l1_lote_em(qs,r,2,ids,area)==2,"duas buscas");
    afirmar(ids==[1,0,1,0,0,2],"desempate por ID");
    afirmar(perfil_regioes_l1(r)==[1264,2,1,2,0,0],"perfil");
    imprimir("AXIA-OK");
}
```

O segundo argumento de `preparar_regioes_l1` escolhe a política. Com `falso`, a entrada menos recentemente usada sai quando a tabela está cheia. Com `verdadeiro`, se a próxima falta pedir a última chave expulsa, a mais recente pode sair. Após esse desvio, a política exige quatro chaves distintas antes de permitir o próximo, contando a que acabou de entrar. A chave expulsa não guarda IDs. A consulta precisa ser resolvida de novo. Em ambos os casos, a primeira busca de uma chave ausente usa o plano copiado e a pergunta original.

`topk_l1_lote_em` devolve o número de buscas efetivas no lote. Ele pode ser zero mesmo com consultas presentes. A saída e a área de trabalho seguem as regras de [consultas em lote](#consultas-em-lote). O cache pertence a uma instância com índice e k fixos. O plano, os fluxos e os caches que compartilham o índice são para uso sequencial.

`perfil_regioes_l1` retorna seis inteiros, na ordem abaixo.

| Campo | Significado |
|---|---|
| Bytes | 1.200 + 32k bytes adicionais, incluindo as quatro listas de IDs |
| Ocupação | Quantidade de respostas presentes após o lote, de 0 a 4 |
| Acertos | Respostas copiadas sem busca no último lote |
| Buscas | Faltas que exigiram busca no último lote |
| Trocas | Substituições com a tabela cheia no último lote |
| Desvios | Trocas que removeram a entrada mais recente no último lote |

Um lote vazio zera os quatro contadores e mantém a ocupação. O preparo percorre os vetores únicos uma vez. O cache acrescenta trabalho com chaves mesmo quando não há acertos. Para decidir entre este recurso, o plano direto e o fluxo adaptativo, meça um ciclo completo com a distribuição de interesse. Se não houver acertos no seu perfil, use o plano diretamente. Nas sequências de seis chaves do [teste de pior caso](https://github.com/Samuklvm/Axia/blob/main/experimentos/EXP-100-regioes/src/limite.ax), LRU faz menos buscas que a política de retorno. Veja [método e controles](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-100-regioes).

### Filtro de bytes

Quando as linhas estão dispersas, é possível examinar primeiro um código de 32 bytes de cada vetor. A busca mantém os valores originais no índice. Neste exemplo, depois dos dois primeiros IDs, nenhum dos trinta restantes pode melhorar a resposta.

```ax
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let base: Lista[Lista[Inteiro]] = [];
    para i em intervalo(0,32) { lista_adicionar(base,intervalo(i,i+32)); }
    let p = c.preparar_indice_l1(base);
    let f: FiltroL1 = preparar_filtro_l1(p);
    let q = intervalo(0,32);
    afirmar(bytes_filtro_l1(f)==1088,"tamanho");
    afirmar(perfil_filtro_l1(q,f,k=2)==[1,32,30,0,1],"perfil");
    afirmar(topk_l1_filtrado(q,f,2)==[0,1],"vizinhos");
    let ids = intervalo(0,4);
    let area = intervalo(0,trabalho_l1(2));
    afirmar(topk_l1_lote_em([q,q],f,2,ids,area)==1,"reuso");
    afirmar(ids==[0,1,0,1],"ordem");
    imprimir("AXIA-OK");
}
```

`perfil_filtro_l1` devolve passo, quantidade de códigos visitados, descartes e os k IDs em ordem de distância e ID. Os três primeiros campos ficam em zero quando a busca usa o plano padrão. O filtro é opcional. O lote reutiliza a mesma área de `trabalho_l1(k)` e escreve os IDs na lista recebida. O filtro mantém espaço temporário para uma consulta. Use instâncias separadas para consultas simultâneas.

A via rápida exige ao menos 16 linhas, k menor que o tamanho da base e coordenadas de base e consulta entre −67.108.864 e 67.108.863. Para bases pequenas ou largas demais, o objeto ocupa 32 bytes. Nos demais casos ocupa 64 + 32 × número de linhas, inclusive se o preparo detectar códigos concentrados e optar pela busca padrão. Conte o preparo ao comparar um único lote. Veja o [experimento](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-096-filtro) para as condições de saturação e os limites de uso.

### Busca por blocos

Para bases com regiões compactas, crie uma vez o diretório `BlocosL1` e reutilize-o. O exemplo mantém três grupos com valores repetidos. A consulta mais próxima do grupo central retorna os dois primeiros IDs desse grupo.

```ax
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let base: Lista[Lista[Inteiro]] = [];
    para x em [0,100,200] {
        para i em intervalo(0,32) { lista_adicionar(base,intervalo(x,x+32)); }
    }
    let p = c.preparar_indice_l1(base);
    let b = preparar_blocos_l1(p);
    let q = intervalo(100,132);
    afirmar(modo_blocos_l1(b)==1 && bytes_blocos_l1(b)==112,"diretorio");
    afirmar(perfil_blocos_l1(q,b,k=2)==[3,2,64,32,33],"perfil");
    afirmar(topk_l1_blocos(q,b,k=2)==[32,33],"desempate");
    let ids = intervalo(0,4);
    let area = intervalo(0,trabalho_l1(2));
    afirmar(topk_l1_lote_em([q,q],b,2,ids,area)==1,"reuso");
    afirmar(ids==[32,33,32,33],"ordem");
}
```

| Operação | Resultado |
|---|---|
| `preparar_blocos_l1(p)` | Diretório sobre o índice existente. As consultas que compartilham esse índice devem ser sequenciais. |
| `modo_blocos_l1(b)` | 0 para o plano padrão, 1 para blocos consecutivos, 2 para colunas. |
| `bytes_blocos_l1(b)` | Bytes adicionais, inclusive se o modo for 0. Some a `bytes_indice_l1(p)` para o total. |
| `perfil_blocos_l1(q,b,k)` | Centros consultados, blocos excluídos, linhas excluídas e os k IDs em ordem. |
| `topk_l1_blocos(q,b,k)` | Os mesmos IDs da referência exaustiva. |
| `topk_l1_lote_em(qs,b,k,ids,area)` | Sobrecarga do lote padrão. O retorno continua contando buscas efetivas. |

Cada bloco usa a primeira linha como centro e guarda a maior distância ao centro. Para uma consulta a distância `d` do centro e raio `r`, todas as distâncias do bloco pertencem ao intervalo de `max(0,d−r)` a `d+r`. O menor extremo superior entre blocos com pelo menos k linhas garante k candidatos. Um bloco só sai se o seu limite inferior **superar** esse valor. Empates seguem para a classificação.

Com menos de 64 linhas ou k acima de 32, a consulta usa o índice padrão. Até 64 blocos, o preparo compara os centros aos pares. Se nenhum par permitir exclusão e o total de linhas for múltiplo de 32, tenta as colunas de uma matriz de 32 linhas. Se também não houver separação, escolhe o modo 0. Acima de 64 blocos, usa blocos consecutivos sem o teste quadrático. Mesmo com modo 1 ou 2, uma consulta pode manter todos os candidatos. Para cargas dispersas, compare com o índice padrão antes de pagar o preparo adicional.

Confira os [testes de empates e extremos](../testes/blocos.ax) e a [bancada](bancada_blocos.ax).

### Consultas em lote

```ax
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let a = intervalo(0,32);
    let b = intervalo(1,33);
    let p = c.preparar_indice_l1([a,b,a]);
    let qs = [a,b,intervalo(0,32)];
    let k = 2;
    let ids = intervalo(0,lista_tamanho(qs)*k);
    let area = intervalo(0,trabalho_l1(k));
    let buscas = topk_l1_lote_em(qs,p,k,ids,area);
    afirmar(buscas==2 && ids==[0,2,1,0,0,2],"busca em lote");
    imprimir(buscas);
}
```

Para cada consulta `i`, leia `k` IDs a partir de `i*k`. O retorno conta buscas efetivas. Em um lote vazio, use uma lista de saída vazia e uma área válida. O retorno será zero.

- Use `1 <= k <= n` e duas listas de inteiros independentes, com exatamente `lista_tamanho(qs)*k` e `trabalho_l1(k)` elementos. Não passe uma consulta como saída ou área. O Core valida todo o lote antes de escrever.
- A área usa `k+80` inteiros de 64 bits. São `k` distâncias, 16 posições reservadas para a consulta compacta e 64 para localizar resultados dentro da chamada. O conteúdo da área após o uso é interno.
- A tabela principal tenta até quatro posições. A partir da segunda expulsão, a Axia também consulta uma vaga de reserva em caso de conflito. As duas tabelas compartilham 512 bytes. A reutilização exige igualdade dos 32 valores, inclusive em consultas guardadas em listas diferentes. Colisões podem causar novas buscas. A tabela é reiniciada a cada chamada. A saída pode ser sobrescrita pela próxima chamada.
- As chamadas ao mesmo índice continuam sequenciais. O lote segue o plano atual. O custo de preparar as listas pode pesar em uma chamada isolada. Veja [testes](../testes/lotes.ax) e [medições](bancada_lotes.ax).

### Escolher e calibrar a busca

O índice começa no plano 0 quando há linhas repetidas e no plano 1 se todas forem distintas. O plano 0 calcula uma distância por grupo e depois percorre os IDs. O plano 1 calcula a distância ao visitar cada ID. Em ambos, as consultas percorrem a ordem original. Uma distância igual à pior já selecionada não elimina um ID anterior. Cada uma das 32 distâncias por coordenada cabe em u32, inclusive nos extremos i32. No índice preparado o Core usa a ordem dos operandos com sinal antes da subtração modular em SSE2 ou a diferença absoluta com sinal em Advanced SIMD. As magnitudes são alargadas sem sinal para somar em 64 bits. A soma máxima é 137.438.953.440.

Use `plano_l1(p)` para ler a escolha e `topk_l1_via(q,p,k,plano)` para testar um caminho sem alterar o índice. A consulta usual `c.topk_l1_preparado(q,p,k)` segue o plano atual. Para cargas repetidas, pode valer a pena medir os dois caminhos.

```axia
fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let x = carregar_features("exemplo_l1",512);
    let p = c.preparar_indice_l1(c.codificar_static(x));
    let qs = c.codificar_static(gerar_consultas(64,2026,x));
    let escolha = calibrar_l1(p,qs,k=10);
    imprimir(plano_l1(p),lista_obter(escolha,1),lista_obter(escolha,2));
    let q = lista_obter(qs,0);
    afirmar(c.topk_l1_preparado(q,p,10)==topk_l1_via(q,p,10,0),"IDs");
}
```

A calibração valida as consultas, amostra até oito delas e usa os mesmos buffers nos dois planos. Após o aquecimento, a ordem é 0, 1, 1, 0, 1, 0, 0, 1. O retorno contém o plano e o dobro das medianas em µs dos planos 0 e 1. A soma dos dois tempos centrais retém meios microssegundos. O índice troca apenas quando o plano concorrente demora menos de 95% do outro. Com resolução insuficiente, conserva a escolha e retorna −1 nos dois tempos. A escolha fica no próprio índice até nova calibração. Se a carga ou o k mudar, repita a medição quando o custo se justificar.

## Pares reversíveis

```axia
fn principais() {
    let v = [3,7,9];
    levantar_em(v);
    afirmar(v==[7,4,4],"coeficientes");
    recompor_em(v);
    afirmar(v==[3,7,9],"inversa");
}
```

Cada par `(a,b)` produz o detalhe `d = b − a` e a aproximação `s = a + trunc(d/2)`. A divisão trunca em direção a zero. Os resultados ficam nas mesmas posições, em i64 modular. Os próximos níveis tratam as posições de passo 2, 4, 8 e assim por diante. A última posição sem par permanece disponível. Para voltar, percorra os níveis em sentido inverso, recupere `a = s − trunc(d/2)` e então `b = a + d`. Descartar os detalhes perde informação. O número de palavras permanece o mesmo.

## Leituras ponderadas

Em uma loja de seis setores, queremos acompanhar quanto a terceira coluna vendeu a mais que a primeira. Em cada linha, atribuímos peso −1 à esquerda, 0 ao centro e +1 à direita. Um acréscimo igual nas três colunas mantém a diferença.

```axia
fn principais() {
    let setores = [1,2,3,4,5,6];
    let pesos = [-1,0,1,-1,0,1];
    let ops = [0,0,3,2,10, 0,0,1,2,3, 2,1,3,2,7];
    let serie = [0,0,0,0];
    let mapa = [0,0,0,0,0,0];
    let plano = projetar_em(setores,3,ops,pesos,serie,mapa);
    imprimir("Plano",plano);
    para valor em serie { imprimir(valor); }
    imprimir("Conferencia",produto_interno(setores,pesos));
}
```

A diferença inicial é (3 + 6) − (1 + 4) = 4. Somar 10 a tudo mantém 4. Somar 3 aos dois setores da esquerda reduz a diferença para −2. O último ajuste acrescenta 7 à direita. Assim, a série é `[4,4,-2,5]`. O plano retornado é 0 e o produto interno da grade final vale 5.

- `produto_interno(v,pesos)` soma os produtos dos elementos correspondentes de duas listas inteiras de mesmo tamanho. Duas listas vazias dão 0.
- `projetar_em(grade,largura,ops,pesos,serie,mapa)` recebe cinco listas distintas de inteiros. A grade tem n > 0 elementos em ordem de linhas e a largura é um divisor positivo de n. Cada uma das m operações ocupa cinco posições consecutivas de `ops` na ordem `x0,y0,x1,y1,delta`, com coordenadas a partir de zero e fins exclusivos. As mesmas regras de [atualização em lote](#grades-e-subconjuntos) se aplicam.
- Reserve exatamente n elementos para os pesos fixos, n para o mapa e m + 1 para a série. A função valida o lote e os tamanhos antes de escrever. Ela preserva os pesos e as operações, preenche o mapa com os prefixos inclusivos dos pesos, escreve a leitura inicial e as m leituras seguintes e atualiza a própria grade. Retorna o mesmo código de plano de `retangulos_em`.
- Todos os cálculos usam inteiros de 64 bits com aritmética modular. O mapa e a série podem ser reutilizados. A função os preenche novamente a cada chamada, sem alocação interna de listas.

A cada operação, a soma varia pelo produto de `delta` com a soma dos pesos na região. Até quatro consultas ao mapa dão essa soma. Para acompanhar um máximo, uma mediana ou uma decisão que depende da grade intermediária, é preciso outro procedimento. Veja os [três métodos da bancada](bancada_leituras.ax).

## Grades e subconjuntos

Imagine uma loja com seis setores, três em cada linha. Para saber o total de vendas nas duas primeiras colunas, some os setores 1, 2, 4 e 5. Se forem muitas consultas, calcule os totais acumulados uma vez.

```axia
fn principais() {
    let v = [1,2,3,4,5,6];
    let forma = [3,2];
    zeta_em(v,forma);
    imprimir(lista_obter(v,4));
    mobius_em(v,forma);
    imprimir(lista_obter(v,4));
    let ajustes = [0,0,3,2,10, 1,0,2,2,-3];
    imprimir(retangulos_em(v,3,ajustes));
    para valor em v { imprimir(valor); }
}
```

A primeira linha imprime `12`. Depois da inversão, o mesmo setor volta a valer `5`. O seletor imprime `0` e a grade final contém `[11,9,13,14,12,16]`. Os ajustes somam 10 a todos os setores e descontam 3 da coluna central.

### Somar e recuperar

As duas transformadas recebem listas de inteiros distintas e não vazias. O primeiro eixo varia mais rápido. As dimensões devem ser positivas e seu produto precisa coincidir com o tamanho dos dados. O Core verifica a forma inteira antes de escrever.

- `zeta_em(v,forma)` substitui cada valor pela soma dos pontos com coordenadas menores ou iguais às suas em todos os eixos. Para `[3,2]`, o índice é `x + 3*y`.
- `mobius_em(v,forma)` calcula as diferenças que invertem a soma. As duas funções retornam `Unit`. Uma referência à mesma lista também enxerga a alteração.
- Com `[2,2,2]`, cada índice é uma máscara de três bits. Por exemplo, a posição 5 acumula os índices 0, 1, 4 e 5. Confira [incidencia.ax](incidencia.ax). O número de elementos dobra a cada novo eixo binário.

O cálculo é modular em 64 bits. A inversão restaura cada padrão de bits, inclusive quando uma soma intermediária ultrapassa a faixa com sinal. Para interpretar uma soma como quantidade física, assegure que o total caiba na faixa desejada.

### Faixas horizontais de uma linha

A partir da 0.10, a seleção automática usa uma rotina nativa para validar faixas e acumular o saldo de escritas. A entrada é uma grade de largura `w` e altura `h`. O custo inicial de diferenciar e recompor as linhas é `2 × (w − 1) × h`. Para cada faixa ativa, subtraia a largura e some 1 se terminar na borda direita ou 2 se terminar antes dela. Um saldo negativo escolhe X. Empates preservam o plano direto. Lotes de pontos mantêm o caminho especializado.

A rotina valida inclusive registros vazios e de delta zero. Se encontrar outra altura ou uma coordenada suspeita, devolve o lote inteiro à validação geral antes da primeira escrita. O [relatório de estabilidade](../README.md#qualidade-das-medições) registra esses tempos em `grade_64x1 auto`.

### Aplicar um lote de alterações

Passe uma grade plana não vazia, a largura positiva que divide seu tamanho e outra lista com grupos de cinco inteiros `[x0,y0,x1,y1,delta]`. O canto inicial entra na região e o final fica de fora. Exige-se `0 <= x0 <= x1 <= largura` e o mesmo para a altura. Regiões vazias e deltas nulos não alteram a grade. Um lote vazio é válido. O Core valida o lote completo antes da primeira escrita.

| Código | Método |
|---|---|
| 0 | Soma direta em cada célula coberta |
| 1 | Diferenças no eixo X, por linha |
| 2 | Diferenças no eixo Y, por coluna |
| 3 | Diferenças nos dois eixos, até quatro cantos por região |

No plano X (código 1), a implementação 0.8.1 usa a largura do retângulo para localizar a segunda borda e avança pela largura da grade para passar à próxima linha. Quando o fim coincide com a borda direita, ela só soma no início. Retângulos vazios e deltas nulos não geram escritas. O lote inteiro é validado primeiro. A seleção ainda minimiza escritas previstas, o que pode divergir da melhor escolha por tempo.

`retangulos_em(v,largura,ops)` aplica o lote e retorna o código que minimiza as escritas previstas na grade. Em caso de empate, vence o menor código. `retangulos_via_em(v,largura,ops,codigo)` exige um código de 0 a 3, aplica a estratégia indicada e retorna `Unit`. Ambas entregam a grade materializada na própria lista. Para comparar os métodos, use cópias independentes da grade inicial. O [ensaio da bancada](bancada_grade.ax) mostra como medir o custo total, inclusive o da escolha automática.

## Derivar uma fórmula durante a compilação

```axia
@jato
fn campo(x: Real, y: Real) -> Real {
    let u = x*x+y;
    retorne u*u + 0.5*y*y - x;
}
fn principais() {
    let v = [0.0,0.0,0.0,0.0,0.0,0.0];
    jato_em(campo,v,2.0,3.0);
    para a em v { imprimir(formatar_f64(a,1)); }
}
```

A chamada escalar `campo(2.0,3.0)` dá 51,5. A lista recebe, na ordem, valor, duas derivadas de primeira ordem e o triângulo superior da Hessiana por linha. O resultado é `[51.5, 55, 17, 60, 8, 3]`. O termo misto 8 aparece uma vez. A diagonal contém derivadas segundas sem divisão por dois.

- Use de um a quatro argumentos `Real` com retorno `Real`, variáveis locais `let`, constantes decimais de até 15 algarismos, parênteses, soma, subtração, negação e produto. Dentro da fórmula, todos os números são reais. O corpo tem limite de 256 tokens e o grafo completo de 448 nós.
- Para dimensão $d$, passe uma `Lista[Real]` com exatamente $1+d+d(d+1)/2$ elementos. São 3, 6, 10 ou 15 posições. Reutilize a mesma lista em um laço. Cada chamada sobrescreve o conteúdo. A rotina retorna `Unit`. A auditoria exibe separadamente os bytes de temporários de pilha para x64 e ARM64. Os nomes dos campos mudaram na versão 0.4.0-dev.
- O compilador verifica o tipo. A rotina verifica o tamanho antes de escrever. O cálculo usa f64. Derivar o polinômio formal preserva o significado algébrico, com arredondamento ao avaliar. Use entradas e intermediários finitos.

## Prever uma observação sem atualizar todo o sistema

```axia
@reversivel(4096) @orbita
fn passo(x: Inteiro) -> Inteiro { retorne (x+1)%4096; }

@observacao(4096) @previsao(passo)
fn quadrante(x: Inteiro) -> Inteiro { retorne (x%16)/4; }

fn principais() {
    let c = estado_de(quadrante,3);
    let futuro = saltar(quadrante,c,1);
    imprimir(quadrante(3),saida_de(quadrante,futuro));
    imprimir(saltar(passo,3,-4));
}
```

A primeira linha imprime `0 1` e a segunda imprime `4095`. Começando em 0 e em 3 vemos o mesmo quadrante, mas só a segunda posição muda de quadrante no próximo passo. O compilador separa esses casos e reúne 0 e 16, que sempre produzem o mesmo sinal.

| Contrato | Segundo argumento de `saltar(f, estado, passos)` | O que ele garante |
|---|---|---|
| `@orbita` sobre `@reversivel(N)` | Estado original | Avanço ou recuo na permutação |
| `@quociente(passo)` sobre `@observacao(N)` | Valor observado, por exemplo `fase(x)` | A observação basta para prever a próxima. Um par que diverge impede a compilação |
| `@previsao(passo)` sobre `@observacao(N)` | Código de `estado_de(f,x)` | Conjunto mínimo de estados para toda a sequência. Use `saida_de(f,codigo)` para ler a observação |

O passo deve ser reversível no mesmo domínio. Os saltos aceitam todo o intervalo i64, inclusive o menor inteiro. Rótulos ausentes e índices fora da faixa produzem erro. Os códigos preditivos são internos à função compilada. Não misture códigos de funções ou versões distintas. Eles têm tipo `Inteiro` e o Core confere apenas o domínio em execução.

O contrato opcional `@residuo_max(b)` aceita de 0 a 12. Ele limita a largura fixa do posto necessário para recuperar a entrada a partir da **saída original**. Um estado preditivo preserva o futuro observável. Para recuperar cada detalhe da entrada, use também o posto correspondente à saída original. A auditoria separa o custo lógico em bits do custo das tabelas em bytes.

## Saltos afins

Considere uma máquina de 4.096 estados que avança pela regra $F(x)=(5x+1) \bmod 4096$. Um segundo passo leva a $25x+6$ no mesmo domínio. O Core usa essa propriedade de composição para calcular saltos maiores.

```axia
@orbita @reversivel(4096)
fn mover(x: Inteiro) -> Inteiro { retorne (5*x+1)%4096; }

fn main() {
    let k = 4098;
    imprimir(saltar(mover,3,2));
    imprimir(saltar(mover,3,k));
    imprimir(saltar(mover,81,-2));
}
```

O programa imprime `81`, `81` e `3`, cada um em sua linha. Com uma distância literal, o Core incorpora os coeficientes ao código. Com uma variável, divide a distância pelo tamanho de um bloco e combina os coeficientes do bloco e do resto. Nos dois casos, o estado precisa pertencer ao domínio, mesmo para distância zero.

Rode `axia audit matematica/bancada.ax` na pasta do Core. Para `mover`, procure `indice_bytes=520 metodo=afim base=64 geral_bytes=32770`. São 64 pares de coeficientes para os restos e 64 para os blocos, mais 8 bytes de cabeçalho. O campo `tabela_bytes` mede separadamente o mapa direto e inverso. A auditoria informa o índice escolhido na compilação. Uma chamada com distância literal dispensa a leitura desse índice.

A especialização exige estados consecutivos a partir de zero, domínio e período que sejam potências de dois, uma regra afim válida para cada estado e um índice menor. A implementação cobre domínios de 4 a 4.096 estados e períodos a partir de 2. Os outros casos continuam usando os ciclos. Veja os [testes](../testes/saltos.ax) e os [dois domínios de rotas](rotas.txt).

## Escreva um contrato

```axia
@reversivel(8)
fn girar(x: Inteiro) -> Inteiro { retorne (x + 3) % 8; }

@observacao(8)
fn paridade(x: Inteiro) -> Inteiro { retorne x % 2; }

fn principais() -> Unit {
    let x = 5;
    let y = paridade(x);
    let r = residuo(paridade, x);
    imprimir(inversa(girar, girar(x)));
    imprimir(y, multiplicidade(paridade, y), r, recompor(paridade, y, r));
}
```

A primeira linha imprime `5`. A segunda imprime `1 4 2 5`. Entre os quatro ímpares 1, 3, 5 e 7, o valor 5 tem posto 2, contando a partir de zero. Para restaurar cada ímpar, bastam dois bits além da paridade. Usar `@reversivel(8)` na segunda função faz a compilação falhar com o primeiro par em colisão, 0 e 2.

| Operação | Regra |
|---|---|
| `@reversivel(N)` | Exige uma bijeção de 0 até N−1 sobre o mesmo intervalo. Toda entrada é verificada. |
| `@observacao(N)` | Exige uma função total no mesmo domínio. Permite saídas repetidas. |
| `inversa(f, y)` | Recupera a única entrada. Exige a declaração estrita com domínio. |
| `multiplicidade(f, y)` | Conta quantas entradas resultam em y, inclusive zero para saídas ausentes. |
| `residuo(f, x)` | Posição de x na lista crescente das entradas que dão a mesma saída. |
| `recompor(f, y, r)` | Recupera a entrada indicada pelo posto r. Recusa uma saída ausente ou um posto inválido. |

A forma antiga `@reversivel` sem domínio continua sendo apenas metadado de compatibilidade. O relatório a identifica como tal. Ela não habilita `inversa`.

## O que o compilador verifica

Um contrato finito admite uma função de um inteiro para um inteiro, com um único `retorne` ou `return`. A expressão pode usar o argumento, inteiros decimais não negativos até o máximo de i64, negação, parênteses, soma, subtração, multiplicação, divisão inteira, resto e composição com mapas finitos já verificados na ordem do catálogo. Coloque mapas que dependem um do outro no mesmo módulo, em ordem de definição. Efeitos, ramificações, recursão, ponto flutuante e chamadas arbitrárias ficam fora do fragmento.

A semântica de i64 é a do Core. Verifica-se a faixa do resultado final de cada função e das entradas em cada chamada, inclusive dentro de uma composição. A divisão por zero em uma única linha da tabela rejeita toda a função. A avaliação segue a precedência aritmética do Core e usa operações inteiras. As aproximações de logaritmos só participam do relatório.

- O domínio tem de 1 a 4.096 valores. O corpo permite até 128 tokens antes do fechamento, contando a chave inicial. O orçamento somado é de 1.048.576 unidades, cobrando N vezes o número desses tokens mais oito por entrada.
- A tabela verificada é a mesma que vai para o executável. A consulta usa índices limitados e não reavalia o corpo. Um acesso fora do domínio encerra a execução com erro.
- O custo inclui armazenamento de tabelas. A coluna `tabela_bytes` mede a carga útil lógica por mapa, sem os cabeçalhos de texto, alinhamento, código e eventual compartilhamento de literais. O posto em execução ocupa um inteiro de 64 bits. O limite teórico em bits não empacota automaticamente um arquivo.

## Por que o posto é suficiente

Para a saída $y$, defina a lista crescente $C_y$ de entradas $x$ com $f(x)=y$ e o tamanho $m_y=|C_y|$. O índice $r$ de $x$ nessa lista completa a descrição. Os pares válidos são precisamente aqueles com $0\le r<m_y$. Cada entrada aparece uma vez. O compilador relê a tabela empacotada e verifica a volta de todas as entradas.

Se a saída já é conhecida e a largura auxiliar é fixa, a pior classe exige $2^b\ge\max_y m_y$. O índice alcança esse mínimo com $b=\lceil\log_2\max_y m_y\rceil$. Uma codificação variável ou com informação lateral é outro problema.

Para $X$ uniforme nas $N$ entradas e $Y=f(X)$, a incerteza residual média é

$$H(X\mid Y)=\frac{1}{N}\sum_{y:m_y>0} m_y\log_2 m_y,\qquad H(Y)=\log_2 N-H(X\mid Y).$$

Por exemplo, em `flutuacoes.ax`, conhecer a contagem de passos para a direita deixa no pior caso 924 trajetórias. São necessários 10 bits fixos auxiliares. A incerteza média é 9,16147 bits se todas as trajetórias forem equiprováveis. Com probabilidade de avanço de 75%, a média passa a 7,12399 bits. O programa usa os pesos reais do modelo nessa segunda conta.

## Representação

| Caso detectado | Dados em palavras de 16 bits | Bytes |
|---|---|---:|
| Função igual à própria inversa | N e tabela direta | 2 + 2N |
| Outra permutação | N, tabela direta e inversa | 2 + 4N |
| Há colisões | N, tabela direta, postos, N+1 deslocamentos e lista concatenada das entradas | 4 + 8N |

A implementação está em [finito.ax](../finito.ax) e [rt/finito.ax](../rt/finito.ax). A biblioteca [informacao.ax](informacao.ax) oferece `largura_finita`, `log2_contagem` e `entropia_contagens`. Esta última recebe contagens inteiras não negativas com soma entre 1 e 2⁵³. Pesos nulos são ignorados. Os logaritmos são aproximações f64 com 48 passos de extração da parte fracionária.

## Limite físico

Estes testes distinguem reversibilidade lógica, entropia de uma distribuição e produção de entropia de um modelo estocástico. O compilador e o processador comum têm operações internas cujo custo físico não foi medido. Leia o [relatório do EXP-083](https://github.com/Samuklvm/Axia/blob/main/experimentos/EXP-083-reversibilidade-finita/README.md) para ver hipóteses, resultados e os critérios de um teste físico.
