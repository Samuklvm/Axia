# EXP-101 · Quando vale a pena abrir o cache de regiões?

Hipótese registrada antes do piloto. Uma sondagem determinística das seis primeiras e das seis últimas consultas consegue evitar a preparação completa em lotes interiores e detectar o retorno de projeções repetidas. Exigir quatro repetições entre consultas diferentes, em lotes de pelo menos doze. Usar uma caixa interior de até oito vetores só para rejeitar candidatos. Antes de usar uma resposta é obrigatório construir a caixa completa.

## Critério por plataforma

Usar a mediana dos quatro processos B na ordem ABBABAAB, com A no commit `92496637f6a93745c7357724a2ea442cbb5bc50c`. Comparar dentro de B, incluindo preparo de plano, reserva, sondagens e execução. O índice já existe. Metas simultâneas por plataforma, sem alterar os limites depois da coleta

- Total de interior até 110% do fixo, sem construir a caixa completa.
- Totais de retorno e parcial até 70% do fixo, com retorno ao caminho direto após a mudança de fase.
- Menos buscas que o LRU em cinco e nenhum erro de ID em qualquer um dos sete casos.

Registrar também os controles antigos entre A e B, alertando para aumentos acima de 5%. Uma diferença de tempo isolada não estabelece causa. Procurar contraexemplos com bordas enganosas, repetições literais e extremos ausentes da amostra. Nenhum resultado permite inferir um limite competitivo geral.

## Extensão depois do piloto local

O piloto de sete perfis ativou a via regional em 8 lotes de retorno, 9 parciais e nenhum interior. Esses perfis não medem o caso em que a sonda acerta a projeção mas a fila não retém as chaves. Acrescentar antes da série principal um controle de seis regiões em rodízio. Se menos de 1/8 das consultas acertarem, passar até três lotes não vazios pelo plano direto. Uma pontuação maior que a do fracasso pode antecipar a volta. Conferir a sequência de decisões, inclusive a volta após o intervalo. As metas de tempo e o limiar de quatro repetições permanecem os mesmos.
