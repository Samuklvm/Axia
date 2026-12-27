# EXP-091 · O custo de escolher como buscar

[Critérios](hipotese.md) · [Resultados](conclusao.md) · [API e exemplos](../../axia/matematica/README.md#escolher-e-calibrar-a-busca) · [Modo energia](../../axia/README.md#medir-energia)

O Core 0.9.0-dev calcula a soma de 32 diferenças absolutas em oito grupos de quatro coordenadas. Cada coordenada i32 do índice é estendida com sinal antes da subtração. A consulta usa i64 restrito ao intervalo de i32. As [instruções](../../axia/alvo.ax) usam SSE2 ou Advanced SIMD. A [busca](../../axia/rt/indice_l1.ax) percorre os IDs originais e só descarta um candidato por distância quando já preencheu as k posições. Em empate prevalece o menor ID.

O plano por grupos guarda as distâncias uma vez por representante. O plano por linhas evita a tabela de distâncias. Os dois aceitam duplicatas. A escolha inicial usa a existência de repetições e ocupa um balde livre depois da construção. A calibração local mede os caminhos no mesmo índice. Nenhum resultado é persistido entre processos. A calibração faz uma escolha de execução sem atualizar os pesos do modelo.

## Reprodução

Baixe a [bancada A](https://github.com/Samuklvm/Axia/tree/dd82a5a6907ea3ad9d1d51ff1581e2c5b32061dc/axia/bin) da sua plataforma. No Linux x64, salve-a como `/tmp/bancada-081` com permissão de execução. A partir da raiz do repositório da versão B, rode em um diretório de saída novo.

```sh
d=experimentos/EXP-091-adaptativo/src
python -B "$d/conferir.py" axia/bin/linux-x64/axia
python -B experimentos/EXP-089-cortex/src/conferir.py axia/bin/linux-x64/axia
taskset -c 0 python -B "$d/comparar.py" /tmp/bancada-081 axia/bin/linux-x64/bancada /tmp/axia-091
```

No Windows x64, a partir da raiz, ajuste o caminho de A.

```powershell
python -B experimentos/EXP-091-adaptativo/src/comparar.py .\anterior\bancada.exe .\axia\bin\windows-x64\bancada.exe .\medicao-091
```

Para ARM64, escolha a bancada de cada versão na pasta da arquitetura correspondente e troque os caminhos dos comandos. No Linux, ajuste a afinidade conforme as CPUs disponíveis ou remova o prefixo `taskset -c 0`. O ensaio Linux ARM64 usou afinidade livre.

O [comparador](src/comparar.py) confere o hash de A, a versão e os controles. São oito processos em ordem ABBA BAAB, com quatro de cada versão. Na busca com índice pronto, cada processo tem um aquecimento e seis rodadas alternando a ordem das buscas. Os dois conjuntos têm 512 linhas e consultas de 32 coordenadas. O exemplo tem 384 linhas distintas. No controle, o primeiro campo de cada linha recebe seu ID. A soma ponderada dos IDs é 907981 no exemplo e 918603 no controle. A referência escalar também verifica todos os IDs de cada consulta. O preparo, a consulta e a calibração têm colunas separadas.

Cada processo B faz ainda uma calibração por base e uma busca de 64 consultas após a escolha. O campo de tempo de cada plano na amostra é a soma dos dois tempos centrais de quatro repetições de oito consultas. A calibração completa inclui validação, aquecimentos e as repetições dos dois planos. As durações de busca da tabela principal precedem essa etapa.

## Outras verificações

O [teste de pares](../../axia/testes/pares.ax) verifica a inversão e casos extremos. O [oráculo Python](src/conferir.py) compara os coeficientes contra uma decomposição recursiva e cobre a entrada do contador com arquivos sintéticos. O teste de L1 contra NumPy requer NumPy. As demais rotinas deste diretório usam a biblioteca padrão do Python.

O modo `--energia` é separado da comparação entre versões. Para a mesma versão e sensor, cada janela válida produz `64 × lotes × 1.000.000 / delta_uj` consultas por joule. Os tempos normais não medem energia. O ensaio de pares confere a bijeção em aritmética modular e não mede dissipação física.
