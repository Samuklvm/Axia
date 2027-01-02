# B-0013 — Rowhammer (Interferência Eletromagnética em DRAM)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Rowhammer (Interferência Eletromagnética em DRAM)

### Natureza da afirmação

O Rowhammer é o acoplamento eletromagnético entre linhas de palavra vizinhas
na DRAM: ativações repetidas da linha agressora fazem o capacitor da célula
vizinha perder carga até inverter o bit. No modelo determinístico da cena,
cada ativação (hammer) incrementa um contador de disturbio \\(d\\) da linha
vítima; quando \\(d\\ge T\\), ocorre um flip e \\(d\\) reinicia em zero. Cada
refresh da linha vítima zera \\(d\\). Com limiar \\(T=50.000\\) hammers,
\\(H=1.000.000\\) hammers e intervalo de refresh \\(R\\):

- se \\(R<T\\), o refresh zera o contador antes de atingir \\(T\\) →
  zero flips (o reset ocorre antes do incremento e cada janela tem no máximo
  \\(R<T\\) incrementos);
- na borda \\(R=T\\), a primeira janela tem \\(R-1\\) incrementos e não
  flipa, mas cada janela completa seguinte tem \\(R\\) incrementos e atinge
  \\(T\\) exatamente no último ciclo antes do próximo reset; com
  \\(k=\\lfloor H/R\\rfloor\\) janelas isso produz \\(k-1\\) flips (para
  \\(H=10^6\\), \\(T=50.000\\), \\(19\\) flips — por isso a mitigação usa
  intervalos estritamente menores que \\(T\\));
- se \\(T<R<2T\\), cada janela completa de refresh produz
  \\(\\lfloor R/T\\rfloor=1\\) flip e o resíduo \\(R-T\\) não chega a \\(T\\).

No baseline \\(R_{\\text{base}}=64.000\\), \\(64.000=50.000+14.000\\) com
\\(0<14.000<50.000\\), então há um flip por janela de refresh; em
\\(H=10^6\\) há \\(\\lfloor10^6/64.000\\rfloor=15\\) janelas (15×64.000=960.000,
resto 40.000<50.000) → **15 flips**.

O mecanismo Axia tem duas camadas: (i) refresh dobrado \\(R_{2\\times}=32.000<T\\)
→ 0 flips (31 refreshes em \\(10^6\\) hammers); (ii) Target Row Refresh (TRR)
\\(R_{\\text{TRR}}=40.000<T\\) → 0 flips com 25 refreshes alvo. Além disso, o
teste implementa um código ECC SECDED: Hamming(71,64) com 7 bits de paridade
em posições potência de dois mais 1 bit de paridade global, totalizando 72
bits para 64 bits de dados. Todo erro de 1 bit em qualquer das 72 posições é
corrigido (síndrome aponta a posição, paridade global ímpar); todo par de
bits (\\binom{72}{2}=2556\\)) é detectado sem correção (paridade global par,
síndrome não nula).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \\(T\\) | limiar de disturbio para flip | 50.000 | hammers |
| \\(H\\) | total de ativações do agressor | 1.000.000 | hammers |
| \\(R\\) | intervalo de refresh da linha vítima | \\(\\mathbb{N}_{>0}\\) | hammers |
| \\(d\\) | contador de disturbio da vítima | \\(0\\le d<T\\) | hammers |
| \\(N_{\\text{flips}}\\) | flips de célula no intervalo \\(H\\) | \\(\\mathbb{N}\\) | flips |
| \\(N_{\\text{refresh}}\\) | refreshes no intervalo \\(H\\) | \\(\\lfloor H/R\\rfloor\\) | refreshes |
| \\(c\\) | codeword SECDED | \\(\\{0,1\\}^{72}\\) | bits |
| \\(s\\) | síndrome Hamming de 7 bits | \\(0\\ldots127\\) | — |
| \\(p_g\\) | paridade global | \\(\\{0,1\\}\\) | — |

### Hipóteses

- **H1 (modelo de disturbio):** o contador incrementa 1 por hammer; flip
  quando \\(d\\ge T\\) com reset para zero; refresh zera \\(d\\) antes do
  incremento daquele ciclo. É um modelo determinístico do acoplamento, não
  uma medição elétrica de um chip específico. Consequência de borda: apenas
  \\(R<T\\) garante zero flips; \\(R=T\\) ainda produz \\(\\lfloor H/R\\rfloor-1\\)
  flips.
- **H2 (limiar):** \\(T=50.000\\) hammers é o limiar da cena; o modelo é
  linear no número de hammers.
- **H3 (mitigação):** refresh dobrado (32.000) e TRR (40.000) são intervalos
  fixos menores que \\(T\\); não há tratamento de erros de 2 bits pelo ECC
  (SECDED apenas detecta).
- **H4 (ECC):** o código é Hamming(71,64) estendido com paridade global,
  palavras de 72 bits; canais simétricos de flip de bit.

### Valores exatos da cena

- Baseline: \\(R=64.000\\), 15 refreshes, 15 flips em \\(10^6\\) hammers.
- Refresh 2×: \\(R=32.000\\), 31 refreshes, 0 flips.
- TRR: \\(R=40.000\\), 25 refreshes, 0 flips (25×40.000=1.000.000 exato).
- ECC: 72 bits totais = 64 dados + 7 Hamming + 1 paridade global;
  72 posições de 1 bit corrigidas; 2556 pares de 2 bits detectados;
  \\(2^7-1=127\\ge72\\) síndromes não nulas distintas.
- Palavra testada: dado = 1234567890123456789, codeword de 72 bits com
  paridade global 0; decodificação limpa devolve estado 0/síndrome 0.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo de disturbio, ECC SECDED, hipóteses e custos |
| L2 | `verify_symbolic.py` | SymPy/Z3: limiares, 15/31/25 refreshes, flips 15/0/0, ECC 72 e 2556 |
| L3 | `verify_numeric.py` | mpmath 130 dps + `mpmath.iv` + dupla via: simulação vs fórmula e bits Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos com seed: simulação vs fórmula, ECC 1/2 bits em palavras aleatórias |
| L5 | `verify_axia.py` | `axia/testes/b0013_rowhammer.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 15→0 flips, 25 TRR, ECC SECDED 72 bits |
| L7 | `verify_regression.py` | Regressão global e auditoria independente (fora deste dossiê) |

## Mecanismo

`axia/testes/b0013_rowhammer.ax` implementa em Axia real o simulador
determinístico `simula(intervalo, limiar, ciclos)` e compara refresh padrão
(64.000 → 15 flips), refresh dobrado (32.000 → 0) e TRR (40.000 → 0, 25
refreshes). No mesmo arquivo, codifica o dado 1234567890123456789 em
Hamming(71,64)+paridade global (72 bits), exercita todas as 72 posições de
erro simples (corrige e restaura o codeword) e todos os 2556 pares de erro
duplo (detecta sem corrigir). `src/mecanismo.ax` repete a comparação
refresh/TRR e afirma a redução de 100% dos flips. O custo é honesto: refresh
dobrado ou TRR gastam banda de memória e tempo de controlador, e o ECC gasta
8 bits de redundância por 64 bits de dados (12,5%) e só detecta erros duplos.

### Classificação honesta

`VERIFIED_BROKEN`: a barreira de flips induzidos por Rowhammer é quebrada
dentro do modelo determinístico da cena — com o mesmo limiar físico
\\(T=50.000\\), a mitigação de refresh (32.000/40.000 hammers) mantém o
contador abaixo do limiar em todos os ciclos (0 flips contra 15 do baseline)
e o ECC SECDED corrige qualquer flip simples e detecta qualquer flip duplo.
A classificação é honesta porque o acoplamento e o limiar físico continuam
existindo; a mitigação paga custo em refreshes extras/TRR e redundância ECC,
e erros de 2 bits são detectados, não corrigidos.
