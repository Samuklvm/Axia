# EXP-091 · Seleção da busca L1, pares reversíveis e energia

Referência A em [0.8.1-dev](https://github.com/Samuklvm/Axia/commit/dd82a5a6907ea3ad9d1d51ff1581e2c5b32061dc). A candidata B é a 0.9.0-dev. Critérios definidos antes dos ensaios.

1. Preservar os dez IDs de cada consulta nas três sementes da referência NumPy, a ordem de empate, as 16.384 coordenadas reconstruídas e os dois tamanhos do índice. Exigir igualdade entre a busca direta e as estratégias por grupos, por linha e calibrada, inclusive com duplicatas intercaladas e extremos i32.
2. Diminuir em pelo menos 20% a mediana da busca preparada de 64 consultas nas duas bases em Linux x64. Usar as mesmas entradas, seis rodadas por base e processo, na ordem ABBA BAAB. Medir separadamente construção, escolha local do plano e consultas. Observar também as grades 64 × 1 e 64 × 48. Investigar pioras de mais de 10% nesses controles. Comparar tempos dentro do mesmo executor.
3. Exigir recuperação exata após a transformação de pares em i64 modular, inclusive em comprimentos ímpares, listas curtas, valores extremos e todos os 65.536 pares de inteiros de oito bits com sinal. Conferir também coeficientes com cálculo independente. O teste mede reversibilidade lógica.
4. Para energia, medir o mesmo trabalho com os dois métodos na ordem ABBA BAAB. Exigir somas idênticas e preservar os valores brutos do contador. Uma leitura ausente, inválida, estacionária ou decrescente não pode gerar eficiência numérica. Conferir a aritmética com controles sintéticos separados. Sem medidor físico, a questão do consumo em joules permanece em aberto.

O experimento usa inferência discreta com pesos fixos. Não envolve treinamento. Os tempos não são uma barreira automática da CI em máquinas compartilhadas.
