## Axia Core 0.1.0 · prévia para x64

O compilador, o emissor de executáveis e a biblioteca de execução deste núcleo são escritos em Axia. É possível compilar programas e recompilar o próprio Core em Linux e Windows sem instalar Python, C, Zig ou um SDK. A distribuição inclui os dois executáveis iniciais e os fontes em `.ax`.

### Comece pelo pacote do seu sistema

- No Windows, extraia **Axia-Core-0.1.0.zip**, abra a pasta extraída no PowerShell e execute `.\bin\windows-x64\axia.exe version`.
- No Linux, extraia **Axia-Core-0.1.0.tar.gz**, entre na pasta e execute `./bin/linux-x64/axia version`.

Use o README incluído para compilar o primeiro programa. Os dois pacotes têm o mesmo conteúdo. O arquivo SHA256SUMS desta página verifica os pacotes. O arquivo de mesmo nome dentro de cada pacote verifica os executáveis.

### Validação

O teste do GitHub recompila o Core com o PATH vazio nos dois sistemas, confere cada geração e testa a emissão cruzada. O pacote contém testes, programas de exemplo e tempos brutos de execução. Em quatro exemplos pequenos no Linux, a razão entre as medianas anterior e nova variou de 1,23× a 17,96×.

### Escopo

Esta prévia independente cobre um subconjunto da linguagem para console x64. O Mako Studio, a interface gráfica, o treinamento e os sensores continuam no caminho de compatibilidade. A versão estável do Mako permanece na v0.7.5. O Core mantém as alocações até o fim do processo. Use fontes confiáveis.

[Guia do Core](https://github.com/Samuklvm/Axia/blob/axia-core-v0.1.0/axia/README.md) · [Medições](https://github.com/Samuklvm/Axia/blob/axia-core-v0.1.0/axia/MEDIDAS.md)
