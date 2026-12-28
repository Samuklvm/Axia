# Origem da primeira semente

O caminho normal começa por um dos binários de [bin](../bin). Após a primeira geração, todo o ciclo de compilação e execução do Core usa Axia e o sistema operacional. A ponte desta pasta serve exclusivamente para repetir a transição histórica a partir do Stage0 da versão v0.7.5. Ela não é importada por `axia.ax`.

A geração 0.19.0-dev foi construída com o [Core 0.18.0-dev](https://github.com/Samuklvm/Axia/tree/92496637f6a93745c7357724a2ea442cbb5bc50c/axia). Com o executável anterior, basta rodar `build axia.ax -o primeira` na nova árvore, recompilar com `primeira` e comparar o resultado com a semente atual.

Para auditar a origem sem usar as sementes distribuídas, obtenha o [repositório completo](https://github.com/Samuklvm/Axia) na revisão da versão e entre em `axia/` no Linux x64. Essa reconstrução alternativa usa o Stage0 C99 e o GCC. Os arquivos de compatibilidade usados na transição vieram da [revisão bd79b39](https://github.com/Samuklvm/Axia/tree/bd79b3995273c2f6d885cb9175d266ff87ba5d1a/axia_native).

```sh
set -eu
d=$(mktemp -d)
gcc -O2 ../axia_native/stage0_c99/axia_c0.c -o "$d/antigo" -lm
cat origem/ponte.ax formato.ax estado.ax arm64.ax leitura.ax alvo.ax reais.ax \
    expressoes.ax comandos.ax matematica/informacao.ax finito.ax jatos.ax saltos.ax orbitas.ax axia.ax > "$d/partida.ax"
"$d/antigo" compile "$d/partida.ax" -o "$d/partida.c"
gcc -O1 -I../axia_native/runtime "$d/partida.c" -o "$d/partida" -lm
"$d/partida" build axia.ax -o "$d/primeira"
chmod +x "$d/primeira"
cmp "$d/primeira" bin/linux-x64/axia
env -i PATH= "$d/primeira" build axia.ax -o "$d/windows.exe" --target windows-x64
cmp "$d/windows.exe" bin/windows-x64/axia.exe
env -i PATH= "$d/primeira" build axia.ax -o "$d/arm64" --target linux-arm64
cmp "$d/arm64" bin/linux-arm64/axia
env -i PATH= "$d/primeira" build axia.ax -o "$d/winarm.exe" --target windows-arm64
cmp "$d/winarm.exe" bin/windows-arm64/axia.exe
```

A ponte adapta três operações de inicialização ao ambiente anterior. O programa transitório lê os fontes do novo compilador, executa o emissor Axia e escreve a primeira imagem ELF. A partir de `primeira`, a emissão de ambos os formatos é direta. Os quatro `cmp` devem terminar com código zero. Os arquivos intermediários ficam no diretório temporário indicado por `$d`.
