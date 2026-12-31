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

A geração 0.26.0-dev usa o [Core 0.25.0-dev](https://github.com/Samuklvm/Axia/tree/57e20e17a2469e317a10977248a6640bb8c77053/axia) diretamente. Compile `axia.ax` com essa semente e recompile o mesmo fonte com o executável obtido. O primeiro executável incorpora o alocador anterior. A segunda e a terceira gerações devem coincidir byte a byte com a distribuição. Para repetir a transição histórica a partir da 0.24, use [juncao.ax](juncao.ax) por meio do [teste automatizado](../../experimentos/EXP-110-literais/src/origem.py) na raiz do repositório.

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

## Core 0.26

**0.20 · Compiler revision 2** · The Portuguese and English signature examples produce identical binaries on each of the four targets. A direct loop over `range` no longer builds a temporary list.

Build `axia.ax` directly with the 0.25 seed, then rebuild twice. The second and third outputs must match the 0.26 distribution byte for byte. Only the earlier 0.24 transition requires `origem/juncao.ax`.

<a id="axia-zh"></a>

## Core 0.26

**0.20 · 编译器修订版 2** · 葡萄牙语和英语签名示例在四个目标平台上分别生成完全相同的二进制文件。直接遍历 `range` 时无需创建临时列表。

直接用 0.25 编译器构建 `axia.ax`，再用输出的编译器连续构建两次。第二代和第三代必须与 0.26 发行版逐字节相同。只有从 0.24 开始的旧流程需要 `origem/juncao.ax`。

<a id="axia-ja"></a>

## Core 0.26

**0.20 · コンパイラ改訂 2** · 署名のポルトガル語版と英語版の例から各ターゲットで同一のバイナリが得られます。`range` を直接反復する際に一時リストを作りません。

0.25 で直接 `axia.ax` をビルドし、生成されたコンパイラでさらに 2 回ビルドします。第 2 世代と第 3 世代が 0.26 配布版とバイト単位で一致することを確認します。`origem/juncao.ax` が必要なのは 0.24 からの移行だけです。
