# B-0077 — Imposto de Emulação Soft-Float e Divisão Sem Unidade Dedicada

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Imposto de Emulação Soft-Float e Divisão Sem Unidade Dedicada

### Natureza da afirmação

MCUs sem FPU nem divisor de hardware (Cortex-M0, RISC-V RV32I) emulam
operações de ponto flutuante por rotinas inteiras (`__aeabi_fmul`,
`__aeabi_fdiv`). Numa transformação por amostra que faz uma multiplicação e
uma divisão por constante, o imposto é de 40 + 120 + 5 = 165 ciclos por
amostra. A barreira é esse imposto de representação: usando ponto fixo
inteiro com recíproco mágico para a divisão por 7, a operação vira
multiplicação + deslocamento exatos, com 9 ciclos por amostra e nenhuma
operação soft-float.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(N\) | amostras processadas (10000) | \(\mathbb{N}\) | amostras |
| \(c_{\text{mul}}, c_{\text{div}}, c_{\text{loop}}\) | custos soft-float: 40, 120, 5 | \(\mathbb{N}\) | ciclos |
| \(c_{\text{imul}}, c_{\text{sh}}, c_{\text{add}}, c_{\text{iloop}}\) | custos inteiros: 3, 1, 1, 4 | \(\mathbb{N}\) | ciclos |
| \(C_{\text{soft}}\) | \(c_{\text{mul}}+c_{\text{div}}+c_{\text{loop}} = 165\) | \(\mathbb{N}\) | ciclos/amostra |
| \(C_{\text{int}}\) | \(c_{\text{imul}}+c_{\text{sh}}+c_{\text{add}}+c_{\text{iloop}} = 9\) | \(\mathbb{N}\) | ciclos/amostra |
| \(M\) | recíproco mágico \(4908534053\) | \(\mathbb{N}\) | — |
| \(s\) | deslocamento \(35\) (\(2^{35}=34359738368\)) | \(\mathbb{N}\) | bits |
| \(x\) | amostra inteira \(0 \le x \le 9999\) | \(\mathbb{N}\) | — |
| \(T_{\text{base}}, T_{\text{Axia}}\) | ciclos totais 1650000 / 90000 | \(\mathbb{N}\) | ciclos |
| \(S\) | ganho \(165/9 = 55/3\) | \(\mathbb{R}\) | — |

### Equações e cenas exatas

\[
M = \left\lfloor \frac{2^{35}}{7} \right\rfloor + 1 = 4908534053,
\qquad 7M = 2^{35} + 3.
\]

Para \(x = 7q + r\) com \(0 \le r \le 6\) e \(x \le 9999\), vale
\(xM = q\,2^{35} + (3q + rM)\) com \(0 \le 3q + rM < 2^{35}\), logo
\(\lfloor xM/2^{35} \rfloor = q = \lfloor x/7 \rfloor\) exatamente. No cenário:
\(T_{\text{base}} = N\cdot165 = 1\,650\,000\) ciclos;
\(T_{\text{Axia}} = N\cdot9 = 90\,000\) ciclos; economia de \(1\,560\,000\)
ciclos; \(S = 55/3 \approx 18{,}3333\times\); a divisão soft era
\(120/165 = 8/11 \approx 0{,}7273\) do custo total.

### Hipóteses

- **H1:** a amostra e o resultado cabem em inteiro de 64 bits e o domínio é
  \(0 \le x \le 9999\) (ou, mais geralmente, \(x < 2^{35}/3\)).
- **H2:** os custos em ciclos são fixos e determinísticos; a multiplicação
  inteira de 64 bits custa 3 ciclos e o deslocamento 1 ciclo.
- **H3:** a divisão inteira por potência de dois é um deslocamento à direita
  (piso para não negativos); o quociente exato de \(x/7\) é o mesmo da
  aritmética inteira.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, identidade mágica, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy: \(7M=2^{35}+3\), cotas de \(3q+rM\); Z3: validade para todo \(q\le1428, r\le6\); ganho \(55/3\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via; bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.300 casos: 10.000 exaustivos + 1.200 sorteados até \(10^9\); fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0077_softfloat_tax.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 1.650.000 → 90.000 ciclos, 18,333× |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0077_softfloat_tax.ax` executa em laço real \(x=0\ldots9999\)
e afirma a igualdade exata `(x * 4908534053) / 34359738368 == x / 7` em cada
iteração; conta os ciclos por bloco de 100 amostras para o baseline soft-float
(165 ciclos/amostra) e para o recíproco inteiro (9 ciclos/amostra), totaliza
1.650.000 vs 90.000 ciclos, calcula o ganho 55/3, a economia de 1.560.000
ciclos e a fração 8/11 do custo gasta em divisão, imprimindo `BITS`,
`SOFTFLOAT` e `AXIA-OK`. `src/mecanismo.ax` repete a verificação exata e as
contas. A divisão por \(2^{35}\) é apenas o deslocamento à direita do modelo
(piso exato), compilado e executado pelo Axia nativo.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a barreira é superada trocando a representação
float pela representação inteira em ponto fixo com recíproco mágico — uma
mudança de paradigma de representação que elimina o imposto soft-float. O
limite de validade é explícito: a identidade do recíproco vale para
\(x < 2^{35}/3\) sem overflow; fora desse domínio seria preciso outro
esquema.
