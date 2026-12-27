# EXP-092 · A bancada deve repetir uma medição?

[Resultados](conclusao.md) · [Critérios](hipotese.md) · [Diagnóstico em Axia](../../axia/matematica/bancada_qualidade.ax) · [Interpretação do TXT](../../axia/README.md#qualidade-das-medições)

O teste comum compara os mesmos métodos da versão anterior. A verificação usa 4 séries de base, 27 de saltos, 20 de grades, 12 de leituras e 6 de busca. Cada alerta repete o grupo inteiro, mesmo quando só um método disparou o alerta. Todas as rodadas permanecem disponíveis. A estabilidade de um processo não demonstra que duas versões tenham o mesmo desempenho.

O [verificador](src/conferir.py) testa a política em dados sintéticos. Também aceita o relatório normal e o relatório com `--confirmar`, nessa ordem. Ele recalcula os desvios e as decisões e confere as amostras contra as seções originais. A [comparação](src/comparar.py) verifica os hashes e a versão dos dois programas, reutiliza os controles do EXP-091 e usa a primeira tentativa de cada grupo. As repetições de B são preservadas em `qualidade.csv`.

## Reprodução

Use os dois executáveis para a mesma plataforma. Obtenha a [bancada da 0.9](https://github.com/Samuklvm/Axia/tree/130af41eb48131e22b74a1c39364603cb6e507a2/axia/bin) e ajuste o caminho da referência. Execute a partir da raiz com Python 3.9 ou superior. A pasta de saída deve ser nova.

```sh
d=experimentos/EXP-092-medicoes/src
python3 -B "$d/conferir.py" axia/bin/linux-x64/axia
python3 -B "$d/comparar.py" /tmp/bancada-09 axia/bin/linux-x64/bancada /tmp/axia-092
```

```powershell
python -B experimentos/EXP-092-medicoes/src/comparar.py .\anterior\bancada.exe .\axia\bin\windows-x64\bancada.exe .\medicao-092
```

Em ARM64 troque o nome da pasta da plataforma. Para repetir a afinidade do ensaio local em Linux, acrescente `taskset -c 0` antes de `python3` se a CPU lógica 0 estiver disponível.

## Seleção de faixas

As referências em [x64](src/faixas-x64.s) e [ARM64](src/faixas-arm64.s) documentam a sequência de instruções emitida por [alvo.ax](../../axia/alvo.ax). Os executáveis distribuídos são gerados pelo Core. O montador externo só é útil para conferir essas sequências. O seletor passa ao [caminho geral](../../axia/rt/incidencia.ax) qualquer lote que não satisfaça o contrato das faixas.

## Distância L1 exata

A primeira candidata deixou inalterada a rotina de distâncias da 0.9. Em dois ensaios locais, pelo menos uma busca excedeu o limite de variação. Na revisão seguinte a distância passou a tratar quatro coordenadas por vetor de 128 bits. A consulta em i64 já está validada no intervalo i32. O código reúne os 32 bits baixos de cada valor. Em [x64](src/distancia-x64.s), a comparação com sinal antecede a subtração modular. Quando x é menor que q, inverter os bits da diferença e somar um produz q − x em u32. Em [ARM64](src/distancia-arm64.s), SABD calcula a magnitude. Os dois caminhos acumulam as magnitudes sem sinal em 64 bits. Isso preserva 4.294.967.295 no caso extremo entre o menor e o maior i32. A soma das 32 magnitudes cabe em i64.
