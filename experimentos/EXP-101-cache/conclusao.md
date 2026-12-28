# EXP-101 · Resultados

[Protocolo e reprodução](README.md) · [Metas](hipotese.md)

## Primeira coleta local no Linux x64

Medianas de quatro processos da 0.19, intercalados com quatro da 0.18. Cada tempo cobre o plano, o preparo específico e 24 lotes. A variação compara duas escolhas disponíveis na 0.19. Não mede a aceleração de toda a linguagem.

| Perfil | Plano µs | LRU µs | Retorno protegido µs | Automático µs | Automático vs. plano | Buscas automáticas | Lotes regionais |
|---|---:|---:|---:|---:|---:|---:|---:|
| Retorno | 8.150,5 | 2.493 | 2.557,5 | 2.358,5 | −71,06% | 1.025 | 8 |
| Parcial | 8.889,5 | 2.518 | 2.444,5 | 2.327 | −73,82% | 1.002 | 9 |
| Interior | 2.566,5 | 3.167 | 3.449,5 | 2.688,5 | +4,75% | 1.536 | 0 |
| Quatro | 2.147 | 1.159 | 1.194 | 1.420 | −33,86% | 4 | 24 |
| Cinco | 2.054,5 | 3.068 | 1.507 | 1.814,5 | −11,68% | 388 | 24 |
| Franja | 2.175,5 | 1.128 | 1.241,5 | 1.251 | −42,50% | 4 | 24 |
| Dupla | 2.214,5 | 1.092 | 1.078 | 1.168,5 | −47,23% | 7 | 24 |

O critério local passou na mediana. Em interior, as quatro medições automáticas foram 2.704, 4.721, 2.673 e 2.591 µs. Os controles fixos correspondentes foram 2.234, 4.742, 2.514 e 2.619 µs. A primeira rodada sozinha ultrapassou a margem de 10%. Nenhuma construiu a caixa completa. Nos quatro últimos perfis, a proteção sempre ligada foi mais rápida que a escolha automática.

## O que a decisão não garante

No rodízio de seis regiões, todas as doze consultas de cada lote acionado exigem busca. A via regional é acionada nos lotes 1 e 5. Os três intermediários evitam o custo de atualizar a fila, mas as buscas continuam necessárias. Na sequência, onze pontos permitem retomar o cache sem esperar a pausa inteira.

Com 129 linhas e 64 consultas, a fase 3 do teste independente tem 52 consultas externas no meio. As pontas distintas deixam o plano direto ativo. Na fase 5, o mesmo tamanho de lote apresenta o engano inverso e inicia uma pausa. As 374.912 posições dos 1.080 lotes do ensaio coincidiram com a ordenação por distância e ID. A bancada principal confere outros 107.520 IDs por via em cada processo B.

## Controles entre versões

Quatro dos 35 controles aumentaram acima de 5% na primeira coleta local. Foram `blocos_intercalada` (+5,19%), `plano_intercalada` (+19,97%), `plano_colapso` (+11,38%) e `ciclo_alternada` (+6,63%). O lote de 64 consultas variou −2,80%, a colisão do filtro −3,23% e o preparo de vetores distintos −2,97%. Há variação entre processos e o plano pode mudar por medição. Esses resultados isolados não determinam a causa dos aumentos.
