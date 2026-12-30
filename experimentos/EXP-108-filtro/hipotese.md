# EXP-108 · Preparação do filtro de bytes

Usar como controle os perfis de filtro da bancada original. A previsão é reduzir em 25% ou mais a mediana do preparo em pelo menos três dos cinco perfis em x64 frente à 0.23, mantendo passo, contagem de descartes e IDs exatos. Para cada perfil, comparar a primeira tentativa de cada processo ABBABAAB, com seis amostras por processo. Incluir casos de colapso, dados dispersos, valores extremos, grupos repetidos e saturação.

Além disso, repetir a meta de 50% de redução de tempo em `pares_64` frente à 0.22 nas duas plataformas x64. A referência 0.23 obteve 35,46% a 41,05% na primeira execução do EXP-105. Usar a mesma função da bancada completa, em processos alternados sobre o mesmo executor, incluindo a preparação do plano e do seletor. A medição isolada tem aquecimento diferente da bancada completa. São ensaios separados.
