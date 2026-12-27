# EXP-093 · Busca L1 em lote

[Resultados nas quatro plataformas](conclusao.md) · [Hipótese e critérios](hipotese.md) · [Uso no Core](../../axia/matematica/README.md#consultas-em-lote) · [Medição](../../axia/matematica/bancada_lotes.ax)

## O que medimos

1. Entre versões, o comparador alterna oito processos na ordem A B B A B A A B. A é o Core 0.10.0-dev e B é o Core 0.11.0-dev. As duas bancadas recebem a mesma carga. Usamos a primeira tentativa de cada processo, sem retirar picos. Preparo e busca preparada são operações distintas.
2. Dentro de B, a referência é um laço com 64 chamadas individuais ao índice pronto e uma lista de resultados por chamada. O lote usa duas listas preparadas antes do cronômetro. Os dois caminhos recebem as mesmas 64 consultas sobre 512 linhas com 384 vetores distintos. O conjunto de consultas usa as primeiras 64 ou 8 linhas da base de controle com o ID na primeira coordenada. No segundo caso, repete o ciclo oito vezes. Nenhum dos perfis representa uma taxa conhecida de repetição em aplicações reais.
3. A comparação inclui validar as entradas, procurar duplicatas e copiar os IDs. A construção do índice, a reserva das listas reutilizáveis, o aquecimento e a conferência dos resultados ficam fora da janela. A ordem dos métodos alterna a cada rodada. A referência escalar verifica cada um dos 640 IDs depois de cada medição.
4. Cada tentativa inclui seis rodadas. Se houver oscilação, os dois métodos repetem uma vez. O modo `--confirmar` sempre repete. O TXT mostra a mediana conjunta e as classificações das duas séries. Os arquivos `lotes.csv` preservam todas as rodadas, incluindo a segunda tentativa quando houver. As colunas de estado se referem à série inteira do processo. Os CSV de buscas e grades seguem o protocolo da primeira tentativa.

## Memória e exatidão

O [índice](../../axia/rt/indice_l1.ax) continua ocupando `24 + 16n + 128u` bytes para `n` linhas e `u` vetores únicos. A área liberada pelos baldes após a construção recebe uma consulta de 128 bytes quando há pelo menos 33 linhas. Abaixo desse tamanho, a consulta compacta fica em espaço adicional reservado com as distâncias. Em ambos os casos, o plano e os IDs originais permanecem intactos.

Cada busca individual reserva `24 + 16k` bytes, com mais 128 para índices pequenos. Na base de 512 linhas, com k igual a 10, são 184 bytes por chamada. Na versão anterior eram 232 bytes, contando cabeçalho, as duas reservas de 4 e 12 inteiros e 10 distâncias. Esses valores excluem a lista externa do laço.

Para o lote da bancada, 640 IDs usam 5.120 bytes de dados e os 90 inteiros de trabalho usam 720 bytes. A capacidade alocada pela criação das listas pode exceder esses tamanhos. Uma guarda verifica que o cursor do alocador do Core permanece igual durante cada lote não vazio. A tabela de 64 posições é local à chamada e testa no máximo quatro posições por consulta. Uma colisão pode causar uma nova busca. Somente a igualdade dos 256 bytes da consulta original permite copiar resultados.

A distância máxima é `32 × (2³² − 1)`. As rotinas [x64](src/nucleo-x64.s) e [ARM64](src/nucleo-arm64.s) validam os limites antes da compactação e acumulam as magnitudes sem sinal em 64 bits. O [teste opcional](src/simd.py) verifica os trechos emitidos nas bancadas de ambos os sistemas, com Unicorn 2. A emulação confere a aritmética e não mede desempenho. O ensaio não mede RAM residente, energia, temperatura ou desempenho de aplicativos externos.

## Reprodução

Na raiz do repositório, use Python 3.9 ou posterior e a [bancada anterior](https://github.com/Samuklvm/Axia/tree/537b84080913e8cde4454e53b792a6ba507ba12e/axia/bin) para a mesma plataforma. O [comparador](src/comparar.py) verifica os hashes e usa uma pasta de saída nova. O [teste independente](src/lotes.py) também aceita os caminhos dos TXT automático e com confirmação, nessa ordem.

```sh
d=experimentos/EXP-093-lotes/src
python3 -B "$d/lotes.py" axia/bin/linux-x64/axia
python3 -B "$d/comparar.py" /tmp/bancada-10 axia/bin/linux-x64/bancada /tmp/axia-093
```

```powershell
python -B experimentos/EXP-093-lotes/src/comparar.py .\anterior\bancada.exe .\axia\bin\windows-x64\bancada.exe .\medicao-093
```

Em ARM64, troque a pasta do alvo. O laboratório Linux local usou `taskset -c 0`. Os tempos podem variar entre processos e máquinas.
