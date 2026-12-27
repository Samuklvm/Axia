# EXP-089 · Do programa original ao Core nativo

**Axia Core 0.8.0-dev** · [Critérios](hipotese.md) · [Medições e limites](conclusao.md) · [API](../../axia/matematica/README.md#córtex-q16-e-busca-l1)

O [programa do interpretador](../../axia_lang/examples/cortex_indice_l1.ax) gera uma base sintética, transforma as entradas em 32 coordenadas Q16 e pede os dez vetores mais próximos de cada consulta. O Core 0.7 parava na anotação de CPU. Agora o mesmo fonte compila e roda sem o interpretador e sem carregar a DLL. O perfil disponível usa os pesos do EXP-002c e oito passos, como a versão v5.

## O que fica preservado

A distância L1 é a soma das diferenças absolutas das 32 coordenadas. Linhas iguais têm a mesma distância até qualquer consulta. O [índice](../../axia/rt/indice_l1.ax) guarda uma linha por grupo e o grupo de cada ID original. Os baldes aceleram a procura de repetições. O agrupamento exige igualdade de todas as coordenadas. IDs voltam à ordem original antes de selecionar os menores valores. Em um empate, ganha o menor ID.

Se `g(i)` é o grupo da linha `i` e `D` é o dicionário de vetores, a reconstrução devolve `D[g(i)]`. O teste verifica essa identidade para cada linha, inclusive após alterações nas listas de entrada. A reconstrução se aplica à matriz inteira **já codificada**. Ela não desfaz o arredondamento para Q16 ou as transformações do modelo.

A distância máxima entre dois vetores aceitos é 32 × (2³² − 1). A subtração e a soma usam i64. Cada consulta calcula uma distância por grupo e visita os IDs originais para realizar uma seleção estável. Com muitos empates ou colisões, o custo da construção pode crescer quadraticamente. Para n linhas e u grupos, o índice ocupa **24 + 16n + 128u bytes**. O espaço de duas tabelas temporárias de construção é reutilizado para distâncias durante a consulta sequencial.

## Reproduzir

No Linux x64, a partir da raiz do repositório, crie uma pasta temporária gravável. O programa original escreve `axia_lang_out/indice_l1.json` nessa pasta. A bancada convencional também gera o TXT.

```sh
set -eu
d=$(mktemp -d)
ax="$PWD/axia/bin/linux-x64/axia"
b="$PWD/axia/bin/linux-x64/bancada"
"$ax" build axia_lang/examples/cortex_indice_l1.ax -o "$d/cortex"
(cd "$d" && env -i PATH= ./cortex && cat axia_lang_out/indice_l1.json)
(cd "$d" && "$b")
"$ax" build axia/testes/cortex.ax -o "$d/testes"
"$d/testes"
```

O [exportador](src/exportar.py) converte os pesos do [modelo v4](../EXP-002c-microkernel-nativo/resultados/run_04/model_params_v4.npz) e os estados iniciais de três sementes do PCG64 em [constantes Axia](../../axia/rt/modelo_v4.ax). O compilador recebe os pesos e estados iniciais. As entradas, as trajetórias e os vizinhos são calculados durante a execução. Para reproduzir a validação independente, use Python e NumPy. A segunda conferência opcional usa o kernel C anterior.

```sh
python -B experimentos/EXP-089-cortex/src/conferir.py "$ax"
gcc -O3 -shared -fPIC experimentos/EXP-002c-microkernel-nativo/src/kernel_axia_q16_v5.c -o "$d/v5.so"
python -B experimentos/EXP-089-cortex/src/conferir.py "$ax" "$d/v5.so"
```

O [verificador](src/conferir.py) compara cada entrada, cada coordenada após oito passos, cada linha reconstruída, as consultas e os IDs contra operações NumPy independentes. O controle externo usa ordenação lexicográfica por distância e ID. O [programa de inspeção](src/inspecionar.ax) exporta os valores individuais. A CI também roda o exemplo original e as verificações nativas.

## Energia por tarefa

A bancada aceita `--carga direta 128` e `--carga indice 128`. As duas cargas executam o mesmo número de consultas e verificam os mesmos resultados. A execução com índice inclui seu preparo uma vez. Para comparar processos inteiros, use um medidor externo ou o [leitor opcional](src/energia.py). As entradas de cada método são geradas novamente em cada processo.

```sh
python -B experimentos/EXP-089-cortex/src/energia.py "$b" --lotes 128
```

Quando houver uma zona Linux powercap legível, acrescente `--zona` seguido do caminho da zona. O leitor só consulta `energy_uj`. Uma execução inicial de cada modo aquece o sistema. Seguem oito processos em ordem ABBA e BAAB. Após cada um, o leitor registra uma janela de repouso de duração semelhante se houver sensor. Ele mantém os valores brutos e deixa nulas as diferenças com queda ou estagnação do contador. Use janelas curtas frente ao período de volta do contador. Duas amostras sozinhas podem deixar uma volta despercebida.

Compare joules por consulta da **mesma zona** com a carga de fundo controlada. Registre também o consumo em repouso, a dispersão entre tentativas e a resolução do medidor. A energia da zona inclui os demais consumidores daquela zona. Para medir a máquina toda é preciso instrumentar a alimentação. Nenhuma dessas medições, isoladamente, determina o calor dissipado por apagamento de bit.
