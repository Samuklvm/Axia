<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

# Origem da primeira semente

**0.20 · Revisão 2 do compilador** · Os exemplos de assinaturas em português e inglês geram o mesmo binário em cada um dos quatro destinos. O laço direto com `range` dispensa a lista intermediária.

O caminho normal começa por um dos binários de [bin](../bin). Após a primeira geração, todo o ciclo de compilação e execução do Core usa Axia e o sistema operacional. A ponte desta pasta serve exclusivamente para repetir a transição histórica a partir do Stage0 da versão v0.7.5. Ela não é importada por `axia.ax`.

A geração 0.25.0-dev usa o [Core 0.24.0-dev](https://github.com/Samuklvm/Axia/tree/ae9872b19dd8a7eb9d3d820cfd1fd02461dfa1f4/axia) e uma junção temporária. O leitor novo usa `juntar_textos` antes que a semente antiga conheça a função. Em uma cópia da árvore, acrescente [juncao.ax](juncao.ax) ao fim de `leitura.ax`, compile `axia.ax` com a 0.24 e restaure o leitor original antes de recompilar com o executável intermediário. A segunda geração deve coincidir byte a byte com o binário distribuído. O [teste da transição](../../experimentos/EXP-110-literais/src/origem.py) automatiza esses passos sem modificar os fontes.

```sh
python -B experimentos/EXP-110-literais/src/origem.py ./axia024 ./axia/bin/linux-x64/axia
```

Para auditar a origem sem usar as sementes distribuídas, obtenha o [repositório completo](https://github.com/Samuklvm/Axia) na revisão da versão e entre em `axia/` no Linux x64. Essa reconstrução alternativa usa o Stage0 C99 e o GCC. Os arquivos de compatibilidade usados na transição vieram da [revisão bd79b39](https://github.com/Samuklvm/Axia/tree/bd79b3995273c2f6d885cb9175d266ff87ba5d1a/axia_native).

```sh
set -eu
d=$(mktemp -d)
gcc -O2 ../axia_native/stage0_c99/axia_c0.c -o "$d/antigo" -lm
cat origem/ponte.ax origem/juncao.ax formato.ax estado.ax arm64.ax leitura.ax alvo.ax reais.ax \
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

A ponte adapta a junção de textos e três operações de inicialização ao ambiente anterior. O programa transitório lê os fontes do novo compilador, executa o emissor Axia e escreve a primeira imagem ELF. A partir de `primeira`, a emissão de ambos os formatos é direta. Os quatro `cmp` devem terminar com código zero. Os arquivos intermediários ficam no diretório temporário indicado por `$d`.

<a id="axia-en"></a>

## Core 0.25

**0.20 · Compiler revision 2** · The Portuguese and English signature examples produce identical binaries on each of the four targets. A direct loop over `range` no longer builds a temporary list.

In a temporary copy, append `origem/juncao.ax` to `leitura.ax` before building with the 0.24 seed. Restore the original reader before rebuilding with that intermediate compiler. Compare the result with the 0.25 seed byte for byte.

<a id="axia-zh"></a>

## Core 0.25

**0.20 · 编译器修订版 2** · 葡萄牙语和英语签名示例在四个目标平台上分别生成完全相同的二进制文件。直接遍历 `range` 时无需创建临时列表。

在临时副本中，将 `origem/juncao.ax` 追加到 `leitura.ax` 末尾，用 0.24 编译器构建。恢复原始文件，再用中间编译器重新构建并与 0.25 版本逐字节比较。

<a id="axia-ja"></a>

## Core 0.25

**0.20 · コンパイラ改訂 2** · 署名のポルトガル語版と英語版の例から各ターゲットで同一のバイナリが得られます。`range` を直接反復する際に一時リストを作りません。

一時コピーの `leitura.ax` に `origem/juncao.ax` を追加し、0.24 でビルドします。元のファイルに戻して中間コンパイラで再ビルドし、0.25 版とバイト単位で比較します。
