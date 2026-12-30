# EXP-105 · Critérios para comparar 0.22 e 0.23

Definimos estes critérios depois dos testes funcionais exploratórios no Windows x64 e antes das medições de tempo em CI.

* Em `pares_64`, reduzir em pelo menos 50% as 68 buscas da 0.22. Conservar as 19 buscas individuais e evitar construir o mapa em `colisao_64`.
* Manter os 92.160 IDs em cada via na mesma ordem da referência escalar da bancada. Exigir igualdade também em todos os casos do verificador independente. Nenhuma tolerância numérica.
* Medir, separadamente, se a mediana do tempo total do seletor em `pares_64` cai pelo menos 50% em Windows x64 e Linux x64. Comparar a 0.23 com a 0.22 no mesmo executor em oito processos ABBABAAB, incluindo o preparo do plano e da estrutura do seletor. Tratar ARM64 como replicação. Relatar os perfis com aumento superior a 5% mesmo se a hipótese principal passar.

A primeira janela de `fim_64` é indistinguível de `pares_64`. Uma construção inútil depois do primeiro lote pode custar mais tempo do que as buscas poupadas. Também há casos em que os extremos escondem consultas inéditas no meio do lote. Manter os dois controles.
