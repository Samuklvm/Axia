# EXP-110 · Hipótese

Um literal com muitos escapes pode ser decodificado em tempo e espaço
lineares, preservando os bytes do texto e os diagnósticos do compilador.
O lexer guarda as partes em ordem e junta todas uma vez ao fechar as aspas.
O caminho sem escapes permanece direto.

Para um literal composto só por `e` escapes de nova linha, o token inclui
um marcador de um byte. A versão anterior copia prefixos de tamanhos
2 até `e+1`. A hipótese prevê reduzir as cópias de conteúdo de
`e(e+3)/2` para `e+1`. A conta de memória deve incluir as tabelas de
ponteiros da lista, mesmo as que deixam de ser usadas durante a expansão.

O teste exige 89 literais com saída idêntica ao oráculo Python, nove
diagnósticos exatos, cinco chamadas inválidas rejeitadas e executáveis
idênticos entre `juntar_textos` e `join_texts`. Uma função local com o
mesmo nome deve continuar tendo precedência.

```sh
python -B experimentos/EXP-110-literais/src/verificar.py CAMINHO_DO_COMPILADOR
python -B experimentos/EXP-110-literais/src/verificar.py ANTERIOR NOVO --comparar-binarios
```

O primeiro comando basta para a integração contínua. O segundo também
compara os diagnósticos e os binários do programa de literais com a
geração anterior. O teste usa a biblioteca padrão Python e um diretório
temporário no qual seja possível executar programas nativos.
