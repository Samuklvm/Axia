# B-0043 — Imposto de Desempacotamento de Bits Sub-Byte (Sub-Byte Bit-Unpacking Tax)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Imposto de Desempacotamento de Bits Sub-Byte (Sub-Byte Bit-Unpacking Tax)

### Natureza da afirmação

Valores de 4 bits (nibbles) armazenados em formato sub-byte ocupam meio byte
por valor; decodificá-los exige extração de bits. No modelo de operações do
teste, o baseline extrai cada valor independentemente: carrega o byte, testa a
paridade e aplica máscara/divisão, totalizando 3 operações por valor:

\[
O_{\text{base}} = 3N = 12288,\qquad
O_{\text{fus}} = 3\cdot\frac{N}{2} = 6144,\qquad
S = \frac{O_{\text{base}}}{O_{\text{fus}}} = 2.
\]

O mecanismo funde o desempacotamento do par no mesmo byte carregado:
\(b = \text{lo} + 16\,\text{hi}\), com \(\text{lo}=b \bmod 16\) e
\(\text{hi}=\lfloor b/16\rfloor\). O formato continua 4 bits por valor
(2048 bytes para 4096 nibbles), sem expansão de armazenamento; o imposto cai
pela metade, mas restam \(3/2 = 1{,}5\) operações por valor.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | número de nibbles | \(4096\) | valor |
| \(b\) | byte empacotado | \(0 \le b \le 255\) | byte |
| \(\text{lo},\text{hi}\) | nibbles do par | \(0 \le \text{lo},\text{hi} \le 15\) | valor |
| \(O_{\text{base}}\) | operações baseline | \(3N = 12288\) | operação |
| \(O_{\text{fus}}\) | operações fundidas | \(3N/2 = 6144\) | operação |
| \(o_f\) | operações por valor no mecanismo | \(3/2 = 1{,}5\) | operação/valor |
| \(S\) | redução do imposto | \(2\) | — |
| \(C_{\text{pack}}\) | bytes armazenados | \(N/2 = 2048\) | byte |

### Hipóteses

- **H1:** cada valor é um nibble \(0 \le v \le 15\), empacotado em pares
  \(b = v_{2j} + 16 v_{2j+1}\).
- **H2:** o baseline executa 3 operações por valor (carga, seleção de nibble,
  extração); o par fundido executa 3 operações por byte para 2 valores.
- **H3:** a sequência de teste é determinística: \(v_i = (5i + 3) \bmod 16\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, identidades de empacotamento, operações e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3: round-trip \(b=\text{lo}+16\text{hi}\), operações 12288/6144, ganho 2, resíduo 1,5 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 vetores aleatórios de bytes/nibbles e fronteiras 0x00/0xFF |
| L5 | `verify_axia.py` | `axia/testes/b0043_bit_unpack.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 12288 -> 6144 operações, 2048 bytes, checksum 184102 |
| L7 | `verify_regression.py` | Regressão global do ledger e da suíte Axia |

## Mecanismo

`axia/testes/b0043_bit_unpack.ax` gera 4096 nibbles determinísticos, empacota em
2048 bytes, extrai cada nibble pelo caminho baseline (3 operações/valor) e pelo
caminho fundido de pares (3 operações/byte), conferindo cada valor e o checksum
ponderado por \(i \bmod 13\) igual a 184102. O total de operações cai de 12288
para 6144 e fixa bits f64 de `2.0`, `12288`, `6144` e `184102`. O
`src/mecanismo.ax` repete o kernel em 256 nibbles (128 bytes), checksum 11362,
e fixa os mesmos bits de ganho.

### Classificação honesta

`VERIFIED_BROKEN`: o imposto de desempacotamento é reduzido de 3 para 1,5
operação por valor ao fundir o par no mesmo carregamento, com saída idêntica e
sem gastar mais memória. O resíduo de 1,5 operação/valor é declarado: o formato
sub-byte ainda cobra um imposto, apenas pela metade.
