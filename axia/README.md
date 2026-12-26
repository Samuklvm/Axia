# Axia Core 0.3.0-dev

Compile um programa Axia ou recompile o próprio compilador usando apenas um executável e arquivos `.ax`. O analisador, o verificador de tipos, o gerador x86-64, os formatos ELF e PE e a biblioteca de execução estão escritos em Axia. Não é preciso instalar Python, C, Zig, montador, linker, bibliotecas de terceiros ou pacotes de desenvolvimento.

Esta é uma prévia para programas de console em **Linux x64 e Windows x64**. O arquivo executável de partida de cada sistema fica em `bin`. Ele já contém a biblioteca de execução para os dois sistemas. Para compilar seus próprios programas, basta copiar o executável compatível com sua máquina.

## Matemática nativa

Com `@jato`, o compilador gera uma rotina de valor, gradiente e Hessiana para uma fórmula polinomial. Com `@previsao`, ele encontra o menor conjunto de estados suficiente para reproduzir todas as observações futuras de uma permutação finita. Rode `audit matematica/previsao.ax` para conferir um caso com redução e um controle sem redução. O [guia](matematica/README.md) cobre também a inversa, a informação descartada, a simulação de energia e os pesos ternários. A [prévia 0.1.0](https://github.com/Samuklvm/Axia/releases/tag/axia-core-v0.1.0) permanece disponível separadamente.

A [bancada de tempo](matematica/bancada.ax) já vem compilada em [Windows](bin/windows-x64/bancada.exe) e [Linux](bin/linux-x64/bancada). Execute em uma pasta gravável. Ela verifica os resultados e cria um arquivo local `Axia-bancada-<PID>.txt` com seis rodadas em microssegundos, sem telemetria. O desempenho depende da máquina e da carga.

## Comece aqui

No pacote extraído, abra a pasta que contém este README. No repositório, entre na pasta `axia`. Escolha um nome de saída novo a cada compilação. O Core se recusa a sobrescrever um arquivo existente.

### Windows x64 · PowerShell

```powershell
$ax = ".\bin\windows-x64\axia.exe"
& $ax version
& $ax check .\exemplos\carga.ax
& $ax build .\exemplos\carga.ax -o .\calculo.exe
.\calculo.exe
```

### Linux x64

```sh
./bin/linux-x64/axia version
./bin/linux-x64/axia check exemplos/carga.ax
./bin/linux-x64/axia build exemplos/carga.ax -o calculo
./calculo
```

A saída de `calculo` deve ser `377848`. No Linux, prefira o pacote tar.gz para preservar a permissão de execução. Se o descompactador remover essa permissão, use `chmod +x bin/linux-x64/axia`.

## Um programa do zero

Salve o trecho em `media.ax` e use `build media.ax -o media.exe` no Windows ou `build media.ax -o media` no Linux com o executável acima.

```axia
fn principais() -> Unit {
    let tempos: Lista[Real] = [12.25, 14.5, 10.75];
    mut soma = 0.0;
    para t em tempos { soma = soma + t; }
    let media = soma / lista_tamanho(tempos);
    imprimir("Tempo médio em ms", formatar_f64(media, 2));
}
```

O resultado é `Tempo médio em ms 12.50`. A opção `--target windows-x64` ou `--target linux-x64` permite gerar o executável do outro sistema. O comando `check` valida o código e as referências sem gravar arquivos.

## Reproduzir os dois compiladores

A cópia inicial de um compilador que compila a si mesmo é chamada de semente. Os comandos abaixo recompilam o Core usando a semente local e verificam se os bytes são iguais aos distribuídos. O Core carrega os módulos ao lado de `axia.ax` e embute os arquivos de `rt/`. Preserve os finais de linha LF para reproduzir os hashes.

### Windows

```powershell
$ax = ".\bin\windows-x64\axia.exe"
& $ax build axia.ax -o segunda.exe
if ($LASTEXITCODE -ne 0) { throw "Falhou a segunda geração" }
.\segunda.exe build axia.ax -o terceira.exe
if ($LASTEXITCODE -ne 0) { throw "Falhou a terceira geração" }
.\terceira.exe build axia.ax --target linux-x64 -o linux
if ($LASTEXITCODE -ne 0) { throw "Falhou a compilação cruzada" }
(Get-FileHash $ax).Hash -eq (Get-FileHash segunda.exe).Hash
(Get-FileHash segunda.exe).Hash -eq (Get-FileHash terceira.exe).Hash
(Get-FileHash .\bin\linux-x64\axia).Hash -eq (Get-FileHash linux).Hash
```

Os três resultados devem ser `True`.

### Linux

```sh
set -e
sha256sum -c SHA256SUMS
env -i PATH= ./bin/linux-x64/axia build axia.ax -o segunda
env -i PATH= ./segunda build axia.ax -o terceira
env -i PATH= ./terceira build axia.ax --target windows-x64 -o windows.exe
cmp bin/linux-x64/axia segunda
cmp segunda terceira
cmp bin/windows-x64/axia.exe windows.exe
```

Os comandos `cmp` terminam silenciosamente se os arquivos forem idênticos. Os hashes publicados em [SHA256SUMS](SHA256SUMS) permitem verificar a integridade. A igualdade demonstra reprodutibilidade. A confiança inicial ainda depende da origem da semente. Há uma [receita de auditoria da primeira geração](origem/README.md).

## Cobertura da prévia

- Funções, recursão, escopos, `let`, `mut`, `se`, `senao`, `enquanto`, `para`, `intervalo` e aliases de controle em inglês. A entrada é `principais()` ou `main()`. Os identificadores usam ASCII.
- `Inteiro` e `i64` têm 64 bits com sinal. Soma, subtração e multiplicação são modulares. A divisão inteira trunca em direção a zero. `Natural` é um alias de inteiro nesta prévia.
- `Real` e `f64` usam SSE2. Literais decimais aceitam ponto e até 15 algarismos, sem expoente. Operações mistas promovem inteiros. `formatar_f64` permite 0 a 12 casas e arredonda empates para o par. `texto` usa até 9 casas. A formatação exige valores finitos com parte inteira na faixa de i64.
- `Booleano`, `Unit`, `Texto` e listas homogêneas. Listas de inteiros e de textos permitem um segundo nível. Índices, tamanhos e cortes de texto usam bytes. `minusculo` cobre ASCII. Caminhos e argumentos aceitam UTF-8.
- Módulos `.ax` locais, entrada e saída, relógio, PID, funções de texto, escape JSON e `blake3_texto`. A leitura aceita arquivos regulares de até 64 MiB. `sistema.criar_diretorio` cria um nível. `sistema.salvar_dados` pode substituir dados. `sistema.criar_dados` usa criação exclusiva. `sistema.microssegundos()` mede intervalos por diferença entre leituras e retorna −1 em caso de falha.
- `@mul_zero` e `@no_mul` proíbem o operador de multiplicação no corpo anotado. Essa regra local não audita a cadeia de chamadas. Os contratos finitos com domínio são verificados. A forma antiga `@reversivel` sem domínio e as demais anotações descritivas são metadados.
- A memória de textos e listas fica reservada até o fim do processo. Prefira tarefas finitas. Recursão profunda pode esgotar a pilha. Use fontes confiáveis, pois programas compilados podem acessar arquivos com suas permissões.

## Limites e arquitetura

O Core é o caminho autônomo para este conjunto de recursos. O compilador de compatibilidade em `axia_native`, o interpretador em `axia_lang`, os sensores, os tensores, o treinamento e o Mako Studio ainda têm dependências próprias. A prévia não executa o Mako completo. Recursos como FFI, arenas, tipos refinados, proveniência, UI e GPU ficam fora deste pacote. Fontes incompatíveis precisam ser adaptadas. O Core não aciona outro compilador como alternativa.

O Linux usa chamadas do kernel e um ELF estático. O Windows usa apenas `KERNEL32.dll` e `SHELL32.dll` do sistema. Ambos recebem o código de máquina e as constantes diretamente do emissor Axia.

| Arquivo | Função |
|---|---|
| [axia.ax](axia.ax) | CLI, importação do runtime e ordem das fases |
| [leitura.ax](leitura.ax) e [estado.ax](estado.ax) | Tokens, tipos, módulos, símbolos, referências e constantes |
| [comandos.ax](comandos.ax) e [expressoes.ax](expressoes.ax) | Checagem e emissão de comandos e expressões |
| [reais.ax](reais.ax) e [alvo.ax](alvo.ax) | Instruções x86-64, chamadas e cálculos em SSE2 |
| [finito.ax](finito.ax) | Verificação exaustiva, classes de preimagem e inversão |
| [orbitas.ax](orbitas.ax) | Refinamento de classes, verificação de quocientes e índice de ciclos |
| [jatos.ax](jatos.ax) | Grafo de expressões, diferenciação formal e emissão nativa SSE2 |
| [formato.ax](formato.ax) | Imagens ELF64 e PE32+ |
| [rt/](rt/) | Memória, texto, números, listas, BLAKE3 e serviços do sistema |
| [testes/](testes/) | Casos válidos, rejeição de fontes e erros de execução |

Consulte as [medições históricas da versão 0.1.0](MEDIDAS.md) e os [testes de recompilação nos dois sistemas](https://github.com/Samuklvm/Axia/actions/workflows/axia-core.yml).
