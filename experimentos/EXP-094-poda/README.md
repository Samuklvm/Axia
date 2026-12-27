# EXP-094 · Poda exata na busca de vizinhos

[Resultados nas quatro plataformas](conclusao.md) · [Hipótese](hipotese.md) · [Exemplo de uso](../../axia/matematica/README.md#poda-exata) · [Perfil na bancada](../../axia/matematica/bancada_poda.ax)

## Por que o corte preserva o resultado

A soma de 16 diferenças absolutas é um limite inferior para a distância L1 de 32 coordenadas. Quando já há k vizinhos, se a soma parcial iguala ou supera a k-ésima distância, o candidato não pode entrar. Os IDs são visitados em ordem crescente e o ID anterior vence o empate. Até preencher a lista, o limite é maior do que qualquer distância permitida.

O plano de grupos calcula a distância no primeiro ID de cada vetor. A ordem da primeira ocorrência é a ordem em que os grupos foram criados. Quando há corte, basta guardar a soma parcial na tabela de distâncias. Ela já perdeu e o limite de entrada nunca aumenta, portanto nenhuma repetição posterior desse vetor pode entrar. O plano de linhas avalia cada ocorrência. Sem duplicatas, os dois planos podem ler os vetores em ordem sem consultar o mapa. As tabelas são reutilizadas, com uma consulta por vez.

## Domínio da rotina

Durante a compactação, o Core verifica se os bits 26 a 31 de cada inteiro i32 são iguais. Para isso, testa os cinco bits superiores de `x XOR (x << 1)`, com aritmética de 32 bits. O segundo bit do campo de plano sinaliza uma base fora da faixa e é preservado durante a calibração. A consulta é verificada separadamente.

Em índices a partir de 16 linhas, quando todos os valores cabem em 27 bits com sinal, cada diferença absoluta é no máximo 134.217.727. A soma de 32 parcelas chega a 4.294.967.264. As somas vetoriais cabem em u32 e são estendidas sem sinal antes da comparação. Para os outros casos, o Core mantém a rotina anterior com soma em 64 bits. O espaço do índice e das listas de trabalho permanece igual ao da 0.11.

| Implementação | Compactação e teste | Distâncias e inserção |
|---|---|---|
| x64 SSE2 | [compacta-x64.s](src/compacta-x64.s) | [poda-x64.s](src/poda-x64.s) |
| ARM64 Advanced SIMD | [compacta-arm64.s](src/compacta-arm64.s) | [poda-arm64.s](src/poda-arm64.s) |

Os fontes acima descrevem os trechos de código emitidos por [alvo.ax](../../axia/alvo.ax). O compilador distribuído não invoca um montador. A rotina especializada também integra a atualização da lista ordenada e o cálculo da distância no mesmo laço. O ganho de tempo mede o conjunto das mudanças.

## Contagem e tempo

O relatório de trabalho usa as primeiras 64 consultas distintas da bancada da 0.11. A base de exemplo tem 384 grupos em 512 linhas. A base distinta tem 512 grupos. Cada uma usa k igual a 10. O controle completo pede os 512 IDs para uma pergunta. O perfil separa o trabalho evitado por corte das duplicatas de vetores. Um corte omite 16 diferenças. Essa quantidade não mede diretamente bytes de RAM, ciclos ou joules.

A execução cronometrada mantém os dois perfis da 0.11 com 64 ou 8 consultas distintas em 64. O comparador alterna oito processos na ordem A B B A B A A B. Usa as primeiras tentativas com todos os picos, mantendo em `lotes.csv` as repetições e os alertas das duas versões. A comparação de lotes entre versões usa a coluna `lote_us`. No TXT de uma única versão, o fator de `lote_l1_resumo` compara as chamadas individuais com o lote daquela mesma versão.

## Controle das grades

A primeira revisão melhorou a busca e aumentou o tempo da grade 64 × 1 em Linux x64. A rotina de grade tinha as mesmas instruções em outro deslocamento. Isso motivou um ensaio específico, sem assumir a causa da diferença. A segunda revisão agrupa quatro adições consecutivas na [recomposição dos prefixos x64](src/prefixos-x64.s). A soma continua seguindo a ordem original. A verificação de fim precede cada bloco e uma cauda escalar trata de zero a três elementos. Para saltos maiores, o percurso de duas pistas permanece idêntico. O teste [faixas.ax](../../axia/testes/faixas.ax) inclui todas as larguras de 1 a 18 e confere cada célula.

## Reprodução

Na raiz, use Python 3.9 ou posterior para a conferência. A referência NumPy do modelo reaproveita o EXP-089. O comparador confere os hashes dos executáveis e exige uma pasta nova. Baixe a [bancada 0.11](https://github.com/Samuklvm/Axia/tree/9d60e424efa5e52a5ebf9a8d191557347b6ae7d2/axia/bin) para a mesma plataforma.

```sh
d=experimentos/EXP-094-poda/src
python3 -B "$d/poda.py" axia/bin/linux-x64/axia
python3 -B "$d/referencia_modelo.py"
python3 -B "$d/comparar.py" /tmp/bancada-11 axia/bin/linux-x64/bancada /tmp/axia-094
```

```powershell
python -B experimentos/EXP-094-poda/src/comparar.py .\anterior\bancada.exe .\axia\bin\windows-x64\bancada.exe .\medicao-094
```

Troque x64 por arm64 conforme o alvo. Para reproduzir a afinidade do ensaio local, acrescente `taskset -c 0` antes de `python3` em Linux, se disponível. A bancada isolada funciona sem Python.
