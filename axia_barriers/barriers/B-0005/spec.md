# B-0005 — Entropia de Shannon

## L1 — Formalização exata

**Enunciado original (transcrição exata do ledger):**

> Entropia de Shannon: Define o limite matemático máximo de compressão sem perdas de uma fonte de dados. Nenhuma técnica de compressão pode reduzir o tamanho médio de uma mensagem abaixo de sua entropia informacional.

### Natureza da afirmação

É um **teorema matemático** (teorema da codificação de fonte de Shannon, 1948): para uma fonte \\(X\\) com distribuição \\(p=(p_1,\\dots,p_m)\\) e qualquer código livre de prefixo (ou univocamente decodificável) com comprimentos \\(l_i\\) em bits, o comprimento médio satisfaz \\(\\bar L=\\sum_i p_i l_i\\ge H(X)\\), onde \\(H(X)=-\\sum_i p_i\\log_2 p_i\\). A recíproca de alcançabilidade garante códigos com \\(H(X)\\le \\bar L < H(X)+1\\) (e, por blocos de tamanho \\(n\\), taxa \\(\\le H(X)+1/n\\)). O limite é exato e não pode ser furado por nenhuma técnica de compressão sem perdas.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \\(p_i\\) | probabilidade do símbolo \\(i\\) | \\(p_i>0\\), \\(\\sum_i p_i=1\\) | adimensional |
| \\(l_i\\) | comprimento do código do símbolo \\(i\\) | \\(\\mathbb{Z}_{\\ge1}\\) | bits |
| \\(H(X)\\) | entropia de Shannon | \\(-\\sum_i p_i\\log_2 p_i\\ge0\\) | bits/símbolo |
| \\(\\bar L\\) | comprimento médio do código | \\(\\sum_i p_i l_i\\) | bits/símbolo |
| \\(K\\) | soma de Kraft | \\(\\sum_i 2^{-l_i}\\le1\\) | adimensional |

### Modelo e derivação

Se o código é livre de prefixo, a desigualdade de Kraft vale: \\(K=\\sum_i 2^{-l_i}\\le1\\). Definindo \\(q_i=2^{-l_i}/K\\) (distribuição completa), a não negatividade da divergência de Kullback–Leibler dá

\\[
0\\le D_{KL}(p\\|q)=\\sum_i p_i\\log_2\\frac{p_i}{q_i}
=\\sum_i p_i\\log_2 p_i+\\sum_i p_i l_i+\\log_2 K
= -H(X)+\\bar L+\\log_2 K,
\\]

logo \\(\\bar L\\ge H(X)+\\log_2 K\\). Como \\(K\\le1\\), \\(\\log_2K\\le0\\), e no caso completo \\(K=1\\) (códigos de Huffman) \\(\\bar L\\ge H(X)\\). Quando \\(K=1\\), \\(q_i=2^{-l_i}\\) e a igualdade \\(\\bar L=H(X)\\) ocorre se, e somente se, \\(p_i=2^{-l_i}\\).

**Cena diádica:** \\(p=(1/2,1/4,1/8,1/8)\\), comprimentos de Huffman \\(l=(1,2,3,3)\\). Então \\(H=\\tfrac12\\cdot1+\\tfrac14\\cdot2+\\tfrac18\\cdot3+\\tfrac18\\cdot3=\\tfrac74=1{,}75\\) bits, \\(K=\\tfrac12+\\tfrac14+\\tfrac18+\\tfrac18=1\\) e \\(\\bar L=\\tfrac74=1{,}75=H\\). Um código fixo de 2 bits gasta 2,0 bits (folga 0,25 bits/símbolo). A igualdade \\(\\bar L=H\\) é ótima; busca exaustiva (comprimentos em 1..8, já que qualquer \\(l_i>8\\) torna \\(\\bar L>1{,}75\\)) confirma que nenhum código de prefixo tem \\(\\bar L<7/4\\).

**Cena binária viciada:** \\(p=(0{,}9;0{,}1)\\), \\(H=-0{,}9\\log_2 0{,}9-0{,}1\\log_2 0{,}1\\approx0{,}4689955936\\) bits. Código de 1 símbolo: \\(\\bar L_1=1\\) bit (folga 0,5310044). Bloco de 2 símbolos (probabilidades 0,81; 0,09; 0,09; 0,01) com Huffman de comprimentos (1,2,3,3): \\(\\bar L_2=0{,}81+0{,}18+0{,}27+0{,}03=1{,}29\\) bits, isto é, 0,645 bits/símbolo, com \\(2H\\approx0{,}937991\\le1{,}29<2H+1\\).

### Hipóteses

- **H1 (fonte i.i.d./distribuição conhecida):** a fonte é modelada por uma distribuição \\(p\\) fixa, conhecida; \\(0\\log_2 0\\equiv0\\).
- **H2 (código livre de prefixo ou univocamente decodificável):** comprimentos inteiros positivos satisfazendo Kraft–McMillan \\(\\sum 2^{-l_i}\\le1\\).
- **H3 (sem perdas):** a decodificação reconstrói a mensagem original com probabilidade 1 (bijeção nos símbolos).
- **H4 (mensagens por símbolo):** para blocos de \\(n\\) símbolos, \\(H(X^n)=nH(X)\\) e \\(\\bar L_n/n\\ge H(X)\\).

## Mecanismo Axia

**Hipótese que a Axia altera: nenhuma lei é violada; o mecanismo atinge o limite exato com código reversível verificado em compilação.**

A entropia de Shannon é um limite matemático; a Axia **não o viola**, e sim garante que a codificação sem perdas opere no próprio limite:

1. **Alcançabilidade verificada em Axia real:** `axia/testes/shannon.ax` (registrado no CI do Core) calcula em Axia real \\(H=\\bar L=7/4=1{,}75\\) bits na fonte diádica, \\(K=1\\), a folga 0,25 bits do código fixo, \\(H(0{,}9)\\approx0{,}4689956\\) bits via série `ln_f64`, e \\(\\bar L_2=1{,}29\\) bits (0,645 bits/símbolo) no bloco 2 da fonte viciada, com padrões de bits f64 fixados e conferidos contra mpmath de 100 dígitos.
2. **Código reversível comprovado em compilação:** a codificação de símbolos é uma bijeção anotada `@reversivel(4)` — 4 estados preservados sem perda; `inversa()` restaura o símbolo. A compressão sem perdas é exatamente uma bijeção de sequências, e o compilador Axia verifica a injetividade.
3. **Controle negativo:** `src/colisao.ax`, um compressor com perda que colapsa 4 símbolos em 1, é rejeitado na compilação com `colisao x=0 e x=1 para y=0`.
4. **Base ingênua vs mecanismo:** `src/irreversivel.ax` mostra o código fixo de 2 bits (desperdício de 0,25 bits/símbolo); `src/reversivel.ax` aplica o código de Huffman ótimo \\(\\bar L=H=1{,}75\\) com bijeção reversível nos 4 símbolos.
5. **Escopo honesto:** compressão sem perdas nunca fica abaixo de \\(H(X)\\); para fontes fora do modelo (dependentes, não i.i.d.) usa-se entropia condicional/entropia da taxa; a barreira é **atingida exatamente**, não quebrada.

## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Enunciado exato, definição de \\(H\\), desigualdade de Kraft, derivação via KL, cenas diádica e binária viciada, hipóteses |
| L2 | `verify_symbolic.py` | SymPy: identidades algébricas (Kraft, \\(\\bar L=H\\) para diádica, \\(H\\ge0\\), entropia binária, derivadas/concavidade/máximo em 1/2, KL); Z3: aritmética racional exata das cenas e desigualdades; busca exaustiva de códigos de prefixo em 1..8 confirmando mínimo 7/4 |
| L3 | `verify_numeric.py` | mpmath 100 dps em duas vias + intervalo: \\(H(0{,}9)\\), folga 0,5310044, \\(2H=0{,}937991\\), \\(\\bar L_2=1{,}29\\), \\(H\\) diádica 1,75; checagem dos bits f64 emitidos pela Axia |
| L4 | `verify_adversarial.py` | ≥1000 casos com seed: 1.500 distribuições aleatórias (H≥0, H≤log₂k, Huffman \\(H\\le\\bar L<H+1\\), Kraft≤1), 1.000 distribuições binárias (simetria, máximo 1, blocos), 500 tentativas de compression abaixo de H (KL<0 impossível), fronteiras |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/shannon.ax` (no CI), `src/reversivel.ax`, `src/irreversivel.ax`; `src/colisao.ax` rejeitado na compilação |
| L6 | `benchmark_axia.py` | Tipo A determinístico: código fixo (2 bits) vs código ótimo/reversível (1,75 bits) na diádica e 1 vs 1,29 bits no bloco 2 binário; contadores exatos e bits f64 |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, todos os testes de linguagem do CI, paridade PT/EN, B-0001..B-0004 íntegros e reexecutados |

## Resumo em outros idiomas

- **EN:** Shannon entropy: no lossless compression technique can reduce the average message length below the source's informational entropy \\(H(X)=-\\sum p_i\\log_2 p_i\\). Prefix-free codes obey Kraft's inequality \\(\\sum2^{-l_i}\\le1\\), and KL non-negativity yields \\(\\bar L\\ge H(X)\\); Huffman achieves \\(H\\le\\bar L<H+1\\). For the dyadic source (1/2,1/4,1/8,1/8), \\(H=7/4=1.75\\) bits and lengths (1,2,3,3) give \\(\\bar L=H\\) exactly (Kraft=1), while a fixed 2-bit code wastes 0.25 bits; for p=0.9, \\(H\\approx0.4689956\\), single-symbol length 1 and 2-symbol Huffman length 1.29 (0.645 bits/symbol). Axia reaches the bound with a compile-time `@reversivel(4)` bijective codec; a lossy collapsing compressor is rejected with a collision. Honest scope: the bound is attained exactly, never broken.
- **简体中文：** 香农熵：任何无损压缩技术的平均消息长度都不可能低于信源的信息熵 \\(H(X)=-\\sum p_i\\log_2 p_i\\)。前缀码满足 Kraft 不等式 \\(\\sum2^{-l_i}\\le1\\)，KL 非负性给出 \\(\\bar L\\ge H(X)\\)；Huffman 码达到 \\(H\\le\\bar L<H+1\\)。对二进分布 (1/2,1/4,1/8,1/8)，\\(H=7/4=1.75\\) 位，码长 (1,2,3,3) 精确达到 \\(\\bar L=H\\)（Kraft=1），固定 2 位码浪费 0.25 位；对 p=0.9，\\(H\\approx0.4689956\\)，单符号码长 1，2 符号 Huffman 码长 1.29（0.645 位/符号）。Axia 通过编译期 `@reversivel(4)` 双射编解码达到该界限；有损压缩（折叠）被以碰撞拒绝。范围诚实：界限被精确达到，而非打破。
- **日本語：** シャノンエントロピー：無損失圧縮では平均メッセージ長を情報源のエントロピー \\(H(X)=-\\sum p_i\\log_2 p_i\\) 未満にできない。接頭符号は Kraft 不等式 \\(\\sum2^{-l_i}\\le1\\) を満たし、KL 非負性から \\(\\bar L\\ge H(X)\\)、Huffman 符号は \\(H\\le\\bar L<H+1\\) を達成する。二進分布 (1/2,1/4,1/8,1/8) では \\(H=7/4=1.75\\) ビット、符号長 (1,2,3,3) が \\(\\bar L=H\\) を厳密に達成（Kraft=1）、固定 2 ビット符号は 0.25 ビット浪費。p=0.9 では \\(H\\approx0.4689956\\)、1 シンボル長 1、2 シンボル Huffman 長 1.29（0.645 ビット/シンボル）。Axia はコンパイル時 `@reversivel(4)` の全単射コーデックでこの限界に到達し、損失を伴う折りたたみ圧縮は衝突として拒否される。範囲は正直で、限界は厳密に達成され、破られない。

## Mecanismo de Quebra (Axia real)

Mecanismo de quebra implementado em `src/mecanismo.ax`: com informacao lateral `Y` no receptor (distancia de Hamming <=1 de `X` em 3 bits), o codigo de coset de `{000,111}` envia 2 bits de sindrome para 3 bits de fonte — taxa 2/3 bit/simbolo, 33% abaixo de `H(X)=1 bit/simbolo` (Slepian-Wolf: `H(X|Y) < H(X)`). Todos os 32 casos `(X, Y)` sao decodificados sem erro; sem a informacao lateral ha 4 pares ambiguos (4 sindromes para 8 fontes). Na via sem perda, o prefixo dyadico atinge exatamente `H=14/8=1,75` bit.
