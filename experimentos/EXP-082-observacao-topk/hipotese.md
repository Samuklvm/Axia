# EXP-082 · Observação da busca Q16 do córtex

O programa [cortex_top10_l1.ax](../../axia_lang/examples/cortex_top10_l1.ax) pede os dez vizinhos de um vetor após oito passos do núcleo discreto. A hipótese é que uma representação de um byte por coordenada permite ignorar distâncias completas com prova local, mantendo os mesmos IDs, ordem e distâncias da busca L1 integral.

## Critérios da rodada 01

Este protocolo registra a rodada confirmatória após ensaios exploratórios. O piloto usou a semente 712604. A rodada 01 usa outra semente, 910247, sobre o mesmo índice. O código de produção permanece inalterado.

1. Exigir zero divergências nos 64 casos do exemplo e em 2.048 novas consultas. Conferir contra a busca v5 e uma referência independente em int64. Falhar diante de qualquer diferença, incluindo empates.
2. Evitar no mínimo 50% das distâncias completas das consultas perturbadas. Os códigos compactos ainda são lidos.
3. Avaliar cada combinação de compilador e instruções separadamente. Exigir redução mínima de 10% na mediana do tempo por consulta em lote. A latência p95 individual pode piorar no máximo 5%. Registrar também p50, p99, custo de preparo, memória e amostras por lote.
4. Para propor uso geral, exigir aprovação nos três perfis e repetição em outro equipamento, incluindo Windows. A etapa atual é de observação.

O ensaio usa a inferência inteira R8 da EXP-002c, os pesos da rodada 04 e os atributos do conjunto axia_full_ast_large. O custo medido começa depois da codificação. Não há treinamento, relaxação diferenciável ou estimativa de qualidade semântica. Os resultados de equilíbrio contínuo correspondem a uma pergunta diferente.

## Por que o descarte preserva a resposta

Para uma coordenada inteira x, use c(x) = limitar(128 + piso(x / 1024), 0, 255). A distância entre códigos pode exceder a distância original dividida por 1024 em no máximo uma unidade. O recorte nas extremidades só aproxima os códigos. Somando em 32 dimensões obtemos

$$
D(q,r) \geq 1024\left(\sum_{j=1}^{32}|c(q_j)-c(r_j)|-32\right).
$$

Antes de preencher a lista não há descarte. Depois, se o limite inferior for maior ou igual à última distância aceita, o candidato não entra. A igualdade é segura porque os IDs são visitados em ordem crescente. Mudar essa ordem exige outra regra de desempate. Em grupos de quatro a rotina pula o grupo inteiro apenas se o limite valer para todos. Candidatos restantes são comparados com as distâncias inteiras originais.

A cópia do índice é privada e somente de leitura. Os vetores têm 32 inteiros com módulo máximo de 2²⁴. A maior distância possível é 2³⁰, representável em int32. O domínio de k é de 1 até o mínimo entre 64 e o tamanho do índice.

## Medição

Execute os testes primeiro. O observador registra as entradas e os IDs da execução normal e devolve ao programa a resposta do kernel original. A comparação posterior usa o mesmo compilador e as mesmas opções para os dois caminhos. As consultas adicionais usam amostragem com reposição e ruído normal de desvio 0,02 antes da codificação. O índice é formado a partir de arquivos do repositório e pode mudar em outra revisão. Os JSON identificam entradas, saídas e fontes por SHA-256.

Alterne a ordem dos métodos e descarte duas rodadas de aquecimento. Tome a mediana de 16 tempos de lote divididos por 2.048. A medição individual inclui a chamada Python/ctypes com os buffers já alocados. A construção do índice é medida à parte. O perfil portátil desabilita AVX2 no comparativo em x86-64. A captura do exemplo ainda usa o kernel habitual do projeto.

~~~sh
python -m pytest -q experimentos/EXP-082-observacao-topk/src/test_observacao.py
python experimentos/EXP-082-observacao-topk/src/observar.py --saida zig-local.json
python experimentos/EXP-082-observacao-topk/src/observar.py --portatil --saida portatil-local.json
python experimentos/EXP-082-observacao-topk/src/observar.py --cc gcc --saida gcc-local.json
~~~

Use Python 3.12, as dependências do projeto, NumPy, PyTorch, pytest e ziglang. O terceiro comando de medição também exige GCC. Cada arquivo de saída precisa ser novo. Em Linux, a opção facultativa `--energia` recebe uma pasta de zona [powercap](https://docs.kernel.org/power/powercap/powercap.html) com `energy_uj` legível. O delta cobre toda a zona durante o lote, incluindo outras cargas. Intervalos com queda do contador ficam sem valor. Sem medição, o campo de energia é nulo.
