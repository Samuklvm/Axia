# B-0012 — Fadiga de Escrita (Write Endurance)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Fadiga de Escrita (Write Endurance)

### Natureza da afirmação

Cada célula NAND suporta no máximo \\(E\\) ciclos de programa/apagamento
(P/E). Com capacidade física \\(C\\) (bytes), o orçamento bruto de bytes
programáveis é

\\[
B_{\\text{bruto}} = C\\cdot E.
\\]

Se cada byte lógico escrito pelo hospedeiro custa \\(\\mathrm{WA}\\) bytes
físicos (amplificação de escrita), a resistência hospedeira total é

\\[
B_{\\text{host}} = \\frac{C\\cdot E}{\\mathrm{WA}}.
\\]

No modelo de amplificação da cena: página de \\(P=16\\,\\mathrm{KiB}\\)
(16.384 B), bloco de \\(B=4\\,\\mathrm{MiB}\\) (4.194.304 B = 256 páginas),
capacidade \\(C=1\\,\\mathrm{TiB}=2^{40}\\) B, endurance \\(E=1000\\) ciclos.
Escrita aleatória de 4 KiB (\\(S=4096\\) B) paga arredondamento de página
\\(P/S=4\\) e coleta de lixo com utilização \\(u=0{,}6\\), fator
\\(1/(1-u)=2{,}5\\), logo \\(\\mathrm{WA}_{\\text{base}}=4\\cdot2{,}5=10\\).

O mecanismo Axia é um log estruturado sequencial alinhado (extensões de
1 MiB = 64 páginas) com separação frio/quente e rodízio de blocos, que
elimina o arredondamento de página e reduz a coleta de lixo:
\\(\\mathrm{WA}_{\\text{mec}}=5/4=1{,}25\\). A resistência hospedeira sobe de
\\(B_{\\text{host,base}}=C E/10=109.951.162.777.600\\) B (100 TiB;
109,951 TB decimais) para \\(B_{\\text{host,mec}}=C E/(5/4)=879.609.302.220.800\\)
B (800 TiB; 879,609 TB decimais), ganho \\(\\mathrm{WA}_{\\text{base}}/\\mathrm{WA}_{\\text{mec}}=8\\).

O teto físico permanece: \\(E=1000\\) ciclos por célula e
\\(N_{\\text{apagamentos}}=C/B\\cdot E=2^{18}\\cdot1000=262.144.000\\)
apagamentos de bloco.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \\(C\\) | capacidade física da NAND | \\(2^{40}\\) | B (bytes) |
| \\(E\\) | endurance por célula/bloco | 1000 | ciclos P/E |
| \\(P\\) | página | 16.384 | B |
| \\(B\\) | bloco (256 páginas) | 4.194.304 | B |
| \\(S\\) | setor lógico | 4096 | B |
| \\(u\\) | utilização do GC | \\(0{,}6\\) | adimensional |
| \\(\\mathrm{WA}\\) | amplificação de escrita | \\(\\ge 1\\) | B físico / B lógico |
| \\(B_{\\text{bruto}}\\) | orçamento bruto \\(C\\cdot E\\) | \\(1{,}0995\\times10^{15}\\) | B |
| \\(B_{\\text{host}}\\) | bytes hospedeiros até a fadiga | \\(\\mathbb{R}_{>0}\\) | B |
| \\(N_{\\text{apag}}\\) | apagamentos de bloco | \\(2{,}62144\\times10^{8}\\) | blocos |
| \\(\\mathrm{TBW}\\) | resistência em TB decimais (\\(10^{12}\\) B) | \\(\\mathbb{R}_{>0}\\) | TB |

### Hipóteses

- **H1 (fadiga):** o desgaste é linear e determinístico: cada bloco suporta
  exatamente \\(E=1000\\) ciclos P/E; não há retenção nem erros de leitura.
- **H2 (amplificação baseline):** escrita aleatória de 4 KiB paga
  \\(P/S=4\\) de arredondamento de página e coleta de lixo com
  \\(u=0{,}6\\), resultando \\(\\mathrm{WA}_{\\text{base}}=10\\).
- **H3 (mecanismo):** log sequencial alinhado a 1 MiB, sem arredondamento
  de página, com GC reduzida, resulta \\(\\mathrm{WA}_{\\text{mec}}=1{,}25\\);
  o rodízio de blocos distribui desgaste uniformemente.
- **H4 (escopo):** o modelo não inclui compressão, deduplicação nem
  retenção de dados; o teto físico \\(C\\cdot E\\) é inviolável.

### Valores exatos da cena

- \\(P/S=4\\), \\(1/(1-u)=2{,}5\\), \\(\\mathrm{WA}_{\\text{base}}=10\\),
  \\(\\mathrm{WA}_{\\text{mec}}=1{,}25\\).
- \\(B_{\\text{bruto}}=1.099.511.627.776.000\\) B.
- \\(B_{\\text{host,base}}=109.951.162.777.600\\) B = 109,9511627776 TB;
  \\(B_{\\text{host,mec}}=879.609.302.220.800\\) B = 879,6093022208 TB.
- Ganho \\(=8\\), blocos \\(=262.144\\), apagamentos \\(=262.144.000\\).
- Simulação de wear leveling: 64 blocos × 100 ciclos → todos com 100.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, fórmula TBW, hipóteses, valores e mecanismo |
| L2 | `verify_symbolic.py` | SymPy/Z3: WA=10 e 1,25; host 8×; orçamento, apagamentos e TBW exatos |
| L3 | `verify_numeric.py` | mpmath 130 dps + `mpmath.iv` + dupla via; bits f64 Axia vs refs |
| L4 | `verify_adversarial.py` | ≥3.000 casos com seed: WA, orçamentos inteiros, wear leveling |
| L5 | `verify_axia.py` | `axia/testes/b0012_write_endurance.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: WA 10→1,25, TBW 109,95→879,61 TB, ganho 8× |
| L7 | `verify_regression.py` | Regressão global e auditoria independente (fora deste dossiê) |

## Mecanismo

`axia/testes/b0012_write_endurance.ax` calcula em Axia real: tamanho de
página/bloco/capacidade, orçamento bruto \\(C\\cdot E\\), amplificação de
escrita baseline e de mecanismo, bytes hospedeiros, TBW decimal, contagem de
apagamentos e uma simulação de rodízio de blocos com 64 blocos e 100 ciclos
(mínimo = máximo = 100). `src/mecanismo.ax` modela a extensão alinhada de
1 MiB (64 páginas, sem arredondamento), confirma \\(\\mathrm{WA}=10\\) vs
\\(1{,}25\\), o ganho de 8× e o rodízio de 32 blocos por 100 ciclos. O custo é
honesto: memória para o mapa de log e coleta de lixo periódica, e o teto
físico de 1000 ciclos P/E por célula continua limitando a vida do meio.

### Classificação honesta

`VERIFIED_BROKEN`: a barreira de fadiga de escrita, tal como quantificada
pela resistência hospedeira, é quebrada de forma mensurável — reduzir a
amplificação de escrita de 10 para 1,25 multiplica por 8 os bytes que o
hospedeiro pode escrever antes da fadiga (de 109,95 TB para 879,61 TB na
mesma NAND de 1 TiB e 1000 ciclos). A classificação é honesta porque o
limite físico subjacente (1000 ciclos por célula e 262.144.000 apagamentos
de bloco) não é eliminado; apenas o desperdício por amplificação é removido.
