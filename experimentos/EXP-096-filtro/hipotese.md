# EXP-096 · Filtro de bytes para a busca L1 dispersa

O controle Q16 do EXP-095 não separou os blocos. Testar uma representação auxiliar por linha, com escala calculada sobre a própria base e comparação vetorial de bytes. Preservar o índice original, a ordem de visitas e o desempate. A referência de versão é a [0.13](https://github.com/Samuklvm/Axia/commit/423cae77fe04cbe5175143ae0ffc2967e51f5bc4).

1. Comparar a ordenação contra todos os pares completos (distância, ID) e recontar os descartes independentemente. Exigir zero divergências com duplicatas, empates, colisões de códigos, consultas externas ao intervalo, extremos i32, k igual a n e dados próximos dos limites do caminho rápido.
2. No exemplo Q16 do EXP-095, com k = 10 e 64 consultas distintas, dispensar a avaliação exata de pelo menos metade das linhas e buscar redução de 10% na mediana da busca por lote no Linux e no Windows x64. Medir também uma base sem duplicatas, consultas perturbadas e um controle sem separação útil.
3. Alternar os dois métodos depois do aquecimento, verificar todos os IDs e repetir o grupo em caso de oscilação. Incluir a codificação das consultas no tempo. Separar tempo de preparo, armazenamento adicional e busca. A comparação de versões usa oito processos A B B A B A A B e as primeiras tentativas, sem excluir resultados negativos. Investigar pioras acima de 10% nos controles. Preservar a exigência de aprovação da CI.
4. Manter o filtro opcional. Um código aproximado só pode excluir um candidato por limite inferior comprovado. Preservar a busca anterior para os casos fora do domínio rápido. Nenhuma conclusão sobre consumo ou tráfego de memória física sem medições próprias.

## Refinamento após o primeiro ensaio local

A faixa total fez o controle de um valor extremo perder seletividade. Testar o intervalo dos segundos extremos das linhas distintas quando houver ao menos 16 vetores diferentes e a faixa original tiver mais de quatro vezes a largura interna. Saturar os códigos da base e da consulta na mesma escala. Adicionar um controle de faixa ampla com vários extremos para expor a limitação restante. Manter os testes anteriores e os custos separados.

O segundo piloto recuperou o caso de um extremo. Com vários extremos, 508 de 512 códigos continuaram iguais. Avaliar um recuo automático ao plano existente para passo maior que um e maioria estrita superior a 75% de um único código. Medir o preparo inclusive no recuo. Essa fração é uma heurística de seleção e não participa da prova de exatidão.
