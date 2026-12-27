# EXP-088 · Hipóteses e critérios de aceitação

Uma grade recebe adições retangulares. Quando o programa observa uma soma com pesos fixos depois de cada alteração, queremos recuperar cada leitura e entregar a grade final. A primeira hipótese é que calcular a contribuição de cada região sobre os pesos evita percorrer a grade a cada leitura. A segunda é que o Core pode acelerar também os programas já escritos com as transformadas do EXP-087.

1. **Correção.** Exigir igualdade de todas as leituras com a atualização direta e de todas as células finais, em aritmética i64 modular. Incluir pesos assinados, sobreposição, dimensões ímpares, pontos, regiões vazias, valores extremos e saídas reutilizadas.
2. **Leituras.** Numa grade de 128 × 96 com 1.024 alterações de 64 × 48, comparar as medianas de seis rodadas alternadas em Linux x64. A meta é reduzir o tempo em pelo menos 5× quando todas as leituras são necessárias. Incluir o preparo dos pesos, a leitura inicial e a grade final. Variar também a frequência de leitura, inclusive o caso de uma única leitura final após a inicial.
3. **Compatibilidade.** Compilar o mesmo programa da bancada 0.6 com as duas versões. Comparar as medições em uma única máquina na ordem A, B, B, A. Meta de redução de pelo menos 20% na mediana do plano automático para blocos grandes. Registrar separadamente os pontos, as duas faixas e o método direto. Preservar os testes existentes de saltos, jatos, transformadas e paridade.

Os tempos são critérios de avaliação desta experiência local. A integração contínua exige a correção dos resultados em cada plataforma e a reprodução dos binários.
