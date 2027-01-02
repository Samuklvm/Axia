# Arquitetura 10 — Cartucho `AXQC v1` e quantização Q4/Q2

> **Status:** implementado no runtime nativo da Axia (M-01B), com empacotamento/desempacotamento bit-exato, proteção esparsa de outliers FP32/FP16, blocos zerados e validação estrutural. O formato é little-endian e independente de arquitetura; a implementação de referência fica em `axia/rt/quant.ax` e a verificação em `milestones/M-01B/verify.py`.

## 1. Visão geral

O `AXQC v1` é um cartucho binário para pesos quantizados em grupos:

- **Q4**: 4 bits por peso, 2 pesos por byte de códigos;
- **Q2**: 2 bits por peso, 4 pesos por byte de códigos;
- **escala própria por grupo** de 32, 64 ou 128 pesos;
- **outliers esparsos** no topo de `|w|` (fração em partes por 10.000, de 0 a 1000), armazenados em FP32 ou FP16;
- **blocos zerados** marcados por bitmap, sem códigos no payload;
- **integridade** por Adler-32 sobre o payload.

O cabeçalho tem 128 bytes fixos. Depois vêm as seções do payload, concatenadas nesta ordem:

```text
[escalas f32 (groups * 4 B)]
[bitmap de grupos zerados (ceil(groups / 8) B)]
[códigos empacotados apenas dos grupos não zerados]
[índices u32 dos outliers, crescentes]
[valores dos outliers: f32 cru ou f16 IEEE]
```

Todos os inteiros, escalas e valores são little-endian. O cartucho não contém cabeçalho de arquivo além dos 128 bytes descritos abaixo.

## 2. Cabeçalho (128 bytes)

| Offset | Tipo | Campo | Descrição |
| ---: | --- | --- | --- |
| 0 | u32 | `magic` | `0x43515841` (`"AXQC"` em little-endian) |
| 4 | u32 | `version` | `1` |
| 8 | u32 | `bits` | `4` (Q4) ou `2` (Q2) |
| 12 | u32 | `group` | `32`, `64` ou `128` |
| 16 | u32 | `n` | número de pesos, `n >= 1` |
| 20 | u32 | `outlier_count` | quantidade de outliers armazenados |
| 24 | u32 | `outlier_frac_bps` | fração pedida em partes por 10.000 (`0..1000`) |
| 28 | u32 | `outlier_fp16` | `0` = outliers em f32; `1` = outliers em f16 |
| 32 | u32 | `group_count` | `ceil(n / group)` |
| 36 | u32 | `zero_group_count` | quantidade de grupos marcados como zerados |
| 40 | u32 | `scale_bytes` | `group_count * 4` |
| 44 | u32 | `bitmap_bytes` | `ceil(group_count / 8)` |
| 48 | u32 | `packed_bytes` | soma de `ceil(lg * bits / 8)` dos grupos não zerados |
| 52 | u32 | `outlier_index_bytes` | `outlier_count * 4` |
| 56 | u32 | `outlier_value_bytes` | `outlier_count * (4 se fp32, 2 se fp16)` |
| 60 | u32 | `payload_bytes` | soma das cinco seções |
| 64 | u32 | `total_bytes` | `128 + payload_bytes` |
| 68 | u32 | `flags` | reservado; o escritor grava `0` |
| 72 | u32 | `payload_adler32` | Adler-32 de `data[128:total_bytes]` |
| 76 | 52 B | `reserved` | zeros |

Onde `lg` é o tamanho efetivo do grupo: `group` para os grupos completos e `n - g * group` para o último grupo parcial.

## 3. Escalas, códigos e quantização

Para cada grupo `g`, com posições `[g*group, min(n, (g+1)*group))`:

1. Outliers do grupo são excluídos do cálculo de escala.
2. `maxabs` é o maior `|w|` em bits de f32 entre as posições restantes.
3. Para Q4, `qmax = 7`; para Q2, `qmax = 1`.
4. A escala é `scale = f32_rn(f64(maxabs) / f64(qmax))`, com arredondamento para o par (RNE).
5. Se `maxabs == 0` ou se a escala arredondada em f32 for zero, o grupo é **zerado**: escala `0`, bit correspondente no bitmap em `1`, nenhum byte de códigos é emitido.
6. Caso contrário, o bit do bitmap é `0` e todos os `lg` pesos do grupo ocupam `ceil(lg * bits / 8)` bytes de códigos. Posições outliers e posições com `+0.0`/`-0.0` recebem código `0`.

A quantização de um peso não outlier é:

```text
qabs = min(qmax, trunc(|w| / f64(scale) + 0.5))
q    = -qabs se w < 0, senão qabs
```

O arredondamento é para o inteiro mais próximo com empate para cima na magnitude (o `+0.5` antes de `trunc`), não RNE. O código é o inteiro em complemento de dois com `bits` bits:

- Q4: `q` em `[-7, 7]`; código `q` se `q >= 0`, senão `q + 16`;
- Q2: `q` em `[-1, 1]`; código `q` se `q >= 0`, senão `q + 4`.

Empacotamento dos códigos, do menor índice para o maior dentro do grupo:

- Q4: dois códigos por byte; índice par vai nos 4 bits baixos, índice ímpar nos 4 bits altos;
- Q2: quatro códigos por byte; `j % 4` ocupa os bits `2*(j % 4)`, do menos significativo para o mais significativo.

No último grupo parcial, os bits altos não usados do último byte são zero. A decodificação de um código não outlier produz `f32_rn(f64(q) * f64(scale))`, também com RNE e saturação em `FLT_MAX` em caso de overflow (implementação nativa emula o cast f32 com saturação).

## 4. Seleção de outliers

A quantidade pedida é:

```text
k = min(n, (n * outlier_frac_bps + 9999) / 10000)   // divisão inteira
```

ou seja, `ceil(n * frac_bps / 10000)`, limitada a `n`.

A seleção é determinística sobre a magnitude em bits de f32 (`absbits = bits_f32 & 0x7fffffff`):

1. Se `k == 0` ou não há pesos não nulos, não há outliers.
2. Se a quantidade de não nulos é `<= k`, todos os não nulos viram outliers; zeros não entram.
3. Caso contrário, seja `T` o k-ésimo maior `absbits` (limiar). Entram todos os pesos com `absbits > T` e, para completar `k`, os primeiros em ordem crescente de índice com `absbits == T`.

Os índices finais são estritamente crescentes e ficam em `[0, n)`. Outliers não participam da escala nem dos códigos quantizados; seus valores originais são guardados na seção final:

- FP32: os 32 bits originais do f32, sem conversão;
- FP16: conversão do f32 para f16 com arredondamento par e saturação em `±65504` (overflow finito satura; subnormal f32 que arredonda para zero vira zero com sinal preservado). Como a entrada não pode conter NaN/Inf, nenhum outlier FP16 é não finito.

Na decodificação, outliers substituem o valor reconstruído na posição correspondente. Para FP16, o valor é ampliado exatamente para f32 (bits originais do half convertidos sem perda).

## 5. Validação e códigos de erro

O leitor valida antes de decodificar:

- tamanho mínimo de 128 bytes;
- `magic` e `version`;
- `bits` em `{4, 2}`, `group` em `{32, 64, 128}`, `n >= 1`, `frac <= 1000`, `fp16` em `{0, 1}`;
- coerência entre `n`, `group`, `group_count`, `zero_group_count`, tamanhos de seção e `total_bytes`;
- `outlier_count <= n` e `outlier_count <= ceil(n * frac / 10000)`;
- `payload_adler32` sobre o payload;
- bitmap: a quantidade de bits `1` deve bater com `zero_group_count`, e a soma dos bytes de códigos dos grupos não zerados deve bater com `packed_bytes`;
- índices de outliers estritamente crescentes e menores que `n`.

Códigos retornados por `sistema.quant_info`, `sistema.quant_desempacotar` e `sistema.quant_medir` em caso de falha:

| Código | Significado |
| ---: | --- |
| `-1` | argumentos/configuração inválidos no empacotamento, ou cartucho curto (< 128 B) na validação |
| `-2` | `magic`/`version` inválidos na validação; no empacotamento, entrada vazia, tamanho não múltiplo de 4 ou valor não finito |
| `-3` | campos/estrutura/tamanhos/bitmap inconsistentes, ou falha de escrita ao salvar arquivo |
| `-4` | Adler-32 do payload divergente |
| `-5` | índices de outliers fora de ordem ou fora de `[0, n)` |

O limite atual do runtime `sistema.ler_texto`/`__ler` é de 64 MiB por arquivo; a matriz 4096×4096 FP32 tem exatamente 67.108.864 bytes e cabe nesse limite. Entradas acima disso não são aceitas pelo leitor binário do runtime.

## 6. API Axia

```axia
fn principais() -> Unit {
    let bytes = sistema.quant_empacotar("pesos.f32", "pesos.axq", 4, 64, 50, falso);
    imprimir("PACK", bytes);
    imprimir("INFO", sistema.quant_info("pesos.axq"));
    let dec = sistema.quant_desempacotar("pesos.axq", "pesos.dec.f32");
    imprimir("UNPACK", dec);
    imprimir("MEDIR", sistema.quant_medir("pesos.f32", "pesos.axq"));
}
```

Assinaturas dos builtins:

- `sistema.quant_empacotar(origem: Texto, destino: Texto, bits: Inteiro, grupo: Inteiro, frac_bps: Inteiro, fp16: Booleano) -> Inteiro` — retorna `total_bytes` em sucesso ou código negativo.
- `sistema.quant_desempacotar(cartucho: Texto, destino: Texto) -> Inteiro` — retorna `n * 4` bytes escritos ou código negativo.
- `sistema.quant_info(cartucho: Texto) -> Texto` — retorna `"ERRO <código>"` ou pares `chave valor`: `n bits grupo frac fp16 out groups zeros scales bitmap packed idxbytes valbytes payload total checksum`.
- `sistema.quant_medir(origem: Texto, cartucho: Texto) -> Texto` — retorna `"ERRO <código>"` ou `rmse <v> lin <v> cos <v> relfro <v> err2 <v> sw2 <v> sh2 <v> dot <v>`. `lin` é o erro máximo absoluto (L∞); `relfro = sqrt(err2/sw2)` e `cos = dot/sqrt(sw2*sh2)` (zero quando `sw2` ou `sh2` é zero). Os números usam 12 casas decimais e notação científica `e<exp>` para magnitudes `>= 1e12`, evitando estouro do formatador inteiro.

## 7. Exemplo de tamanho (matriz 4096×4096, seed 20270103)

Com `N = 16.777.216` pesos FP32 (`67.108.864` bytes), Q4/Q2, grupo 64 e `frac_bps = 50` (0,5%):

| Cartucho | `packed_bytes` | `scale_bytes` | `bitmap_bytes` | `out_count` | `total_bytes` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q4 G64 0,5% FP32 | 8.388.608 | 1.048.576 | 32.768 | 83.887 | 10.141.176 |
| Q2 G64 0,5% FP32 | 4.194.304 | 1.048.576 | 32.768 | 83.887 | 5.946.872 |
| Q2 G64 0,1% FP16 | 4.194.304 | 1.048.576 | 32.768 | 16.778 | 5.376.444 |

Esses números são o resultado real da verificação `milestones/M-01B/raw/type_a_evidence.json`; o pacote `milestones/M-01B/verify.py` compara o cartucho byte a byte com uma implementação independente em Python e rejeita qualquer divergência de cabeçalho, payload, checksum ou índices.
