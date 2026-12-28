# EXP-096 · Onde compensa preparar o filtro

**O lote Q16 dispensou 28.578 das 32.768 avaliações completas e preservou todos os vizinhos.** A busca com o filtro pronto superou a meta de 10% nos dois sistemas x64. Para quem faz uma única consulta ou um único lote, o custo de preparo pode consumir toda a vantagem. A versão mantém a escolha explícita.

## Trabalho e tempo no Linux x64

Cada processo executa 64 consultas distintas a 512 linhas, com 32 coordenadas e k igual a dez. Os métodos alternam de posição após o aquecimento. A codificação dos bytes da consulta entra no tempo filtrado. A construção do índice comum fica fora dos dois tempos. O objeto adicional ocupa 16.448 bytes em cada base. As três primeiras comparações após o ajuste de alinhamento usam uma thread na CPU lógica 2, quatro processos da 0.14 por comparação, seis rodadas da primeira tentativa por processo e 72 amostras por método, sem excluir extremos. A última coluna é a mediana das somas por rodada, em vez da soma das medianas.

| Base | Descartes | Completas pelo filtro | Preparo extra | Padrão | Filtro pronto | Razão | Preparo + lote |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q16 | 28.578 | 4.190 | 102 µs | 174 µs | 77 µs | 2,26× | 178 µs |
| Sem duplicatas | 28.553 | 4.215 | 113,5 µs | 229,5 µs | 82 µs | 2,80× | 195 µs |
| Consulta perturbada | 28.543 | 4.225 | 102 µs | 184 µs | 81 µs | 2,27× | 182 µs |
| Um extremo | 30.271 | 2.497 | 105 µs | 92 µs | 41 µs | 2,24× | 146 µs |
| Vários extremos | 0 | Busca padrão | 95,5 µs | 92 µs | 92 µs | 1,00× | 186 µs |

Os 87,21% do primeiro caso contam candidatos descartados pelo limite. A busca padrão também tem suas próprias otimizações. A porcentagem não mede a redução de instruções, tempo, energia ou tráfego físico de memória.

## Plataformas

Na [execução dos binários finais](https://github.com/Samuklvm/Axia/actions/runs/52195621196), cada ambiente fez uma comparação de oito processos na ordem A B B A B A A B, com A = 0.13 e B = 0.14. A tabela mostra as medianas de 24 tempos Q16 de B, em µs. A razão compara duas buscas dentro da mesma versão. O número de lotes para compensar o preparo é uma estimativa a partir das medianas, arredondada para cima.

| Ambiente | Preparo extra | Padrão | Filtro pronto | Razão | Lotes estimados |
|---|---:|---:|---:|---:|---:|
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52195621196/job/161405275374) | 97,5 | 184,5 | 120 | 1,54× | 2 |
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52195621196/job/161405274923) | 80 | 155,5 | 77,5 | 2,01× | 2 |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52195621196/job/161405275373) | 185 | 164,5 | 122 | 1,35× | 5 |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52195621196/job/161405275236) | 180,5 | 170 | 124 | 1,37× | 4 |

## Resultados desfavoráveis e controles

1. Usar toda a faixa com um valor extremo descartou só 64 candidatos e levou o lote de 92 para 163 µs no primeiro piloto. A escala interna recuperou o caso. Com quatro extremos, o segundo piloto passou de 94 para 167 µs. O teste de maioria evita a busca sem seletividade neste controle. Permanecem o custo de preparar e o espaço alocado.
2. Uma mudança de posição do código coincidiu com perdas de 16%, 20% e 15,38% na grade 64 × 1, reproduzidas [também na CI Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52195311844/job/161404298438). O emissor x64 agora alinha o início dos laços de diferenças e prefixos em 32 bytes. A comparação voltou a 25 contra 25, 25 contra 25 e 26 contra 26 µs. As outras arquiteturas mantêm as instruções anteriores.
3. Nas três comparações locais acima, a busca individual do exemplo piorou 14,52% e o preparo comum da base distinta piorou 31,18%. Em uma sessão a mediana de preparo do exemplo passou de 44 para 176,5 µs. As duas versões mostraram grande dispersão entre processos. Realizamos mais duas comparações mantendo as três primeiras. Nos cinco ensaios juntos, as mudanças foram +8,82% na busca individual do exemplo, +8,51% no preparo da base distinta e +2,22% no preparo do exemplo. Os lotes de 64 e oito consultas variaram −1,52% e 0%. Na CI indicada acima, o preparo da base distinta variou de −4,26% a +8,33% e a busca individual do exemplo de −2,22% a +0,71%. A causa das oscilações locais de preparo permanece aberta. Os dados não permitem prometer ausência de regressões.
4. Incluindo as duas repetições, as 120 medições Q16 por método mantiveram 174 contra 77 µs. O preparo extra ficou em 104 µs e a mediana do primeiro lote com preparo em 179 µs. No controle com vários extremos a busca padrão e a via desativada ficaram em 92 µs, com custo total de 189 µs ao incluir o preparo.

A [referência independente](src/referencia.py) ordena todas as distâncias em inteiros, sem usar o filtro para calcular a resposta esperada. A bancada confirma os IDs a cada rodada. O teste não mede aumento de capacidade cognitiva, gasto em joules ou velocidade de inferência de um modelo completo. Faltam bases maiores, consultas externas à distribuição e medições de tráfego para avaliar a generalização.

[Método, prova e reprodução](README.md) · [Critérios](hipotese.md)
