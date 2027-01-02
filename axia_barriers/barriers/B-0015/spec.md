# B-0015 — Limite de Potência e Rede Elétrica (Power Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Limite de Potência e Rede Elétrica (Power Wall)

### Natureza da afirmação

Um rack com \\(N_{\\text{srv}}=42\\) servidores e \\(s=2\\) chips por
servidor (84 chips) é limitado por dois tetos simultâneos:

1. **Térmico (junção):** \\(T_j = T_{\\text{amb}} + R_{\\text{th}}\\,P_{\\text{chip}}\\),
   com \\(T_{\\text{amb}}=298{,}15\\) K (25 °C), \\(T_{j,\\max}=358{,}15\\) K
   (85 °C) e \\(R_{\\text{th}}=0{,}25\\) K/W. Logo
   \\[
   P_{\\text{chip},\\max}=\\frac{T_{j,\\max}-T_{\\text{amb}}}{R_{\\text{th}}}
   =\\frac{60}{0{,}25}=240\\ \\text{W}.
   \\]
2. **Elétrico (alimentador):** potência total
   \\(P_{\\text{total}}=N\\cdot s\\cdot P_{\\text{chip}}\\cdot \\mathrm{PUE}\\),
   corrente \\(I=P_{\\text{total}}/V\\), com \\(P_{\\text{feed}}=10.000\\) W em
   \\(V=240\\) V (\\(I_{\\max}=41{,}6667\\) A). O número máximo de servidores é
   \\[
   N_{\\max}=\\left\\lfloor
   \\frac{P_{\\text{feed}}}{s\\,P_{\\text{chip}}\\,\\mathrm{PUE}}
   \\right\\rfloor.
   \\]

**Baseline:** \\(P_{\\text{chip}}=250\\) W e \\(\\mathrm{PUE}=1{,}5\\). Então
\\(T_j=298{,}15+0{,}25\\cdot250=360{,}65\\) K \\(>358{,}15\\) K (viola o
limite térmico em 2,5 K); \\(P_{\\text{IT}}=84\\cdot250=21.000\\) W;
\\(P_{\\text{total}}=21.000\\cdot1{,}5=31.500\\) W (3,15× o alimentador);
\\(I=131{,}25\\) A; \\(N_{\\max}=\\lfloor10.000/750\\rfloor=13\\) servidores
(13×750=9.750≤10.000<10.500=14×750).

**Mecanismo Axia:** chip eficiente \\(P_{\\text{chip}}=60\\) W com
resfriamento líquido \\(\\mathrm{PUE}=1{,}05\\). Então
\\(T_j=298{,}15+0{,}25\\cdot60=313{,}15\\) K, com margem de 45 K;
\\(P_{\\text{IT}}=84\\cdot60=5.040\\) W; \\(P_{\\text{total}}=5.040\\cdot1{,}05
=5.292\\) W (52,92% do alimentador, \\(I=22{,}05\\) A);
\\(N_{\\max}=\\lfloor10.000/126\\rfloor=79\\) servidores
(79×126=9.954≤10.000<10.080=80×126), ganho
\\(79/13\\approx6{,}0769230769\\times\\). Economia:
\\(31.500-5.292=26.208\\) W (83,2% do total baseline). Overhead de
refrigeração: \\(10.500\\) W no baseline vs \\(252\\) W no mecanismo, razão
\\(10.500/252=125/3\\approx41{,}6667\\times\\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \\(N_{\\text{srv}}\\) | servidores no rack | 42 | servidores |
| \\(s\\) | chips (sockets) por servidor | 2 | chips/servidor |
| \\(P_{\\text{feed}}\\) | capacidade do alimentador | 10.000 | W |
| \\(V\\) | tensão elétrica | 240 | V |
| \\(P_{\\text{chip}}\\) | potência por chip | baseline 250, mecanismo 60 | W |
| \\(\\mathrm{PUE}\\) | eficiência energética do datacenter | base 1,5; mec 1,05 | adimensional |
| \\(T_{\\text{amb}}\\) | temperatura ambiente | 298,15 (25 °C) | K |
| \\(T_{j,\\max}\\) | temperatura máxima de junção | 358,15 (85 °C) | K |
| \\(R_{\\text{th}}\\) | resistência térmica junção-ambiente | 0,25 | K/W |
| \\(P_{\\text{chip},\\max}\\) | potência térmica máxima por chip | 240 | W |
| \\(T_j\\) | temperatura de junção | \\(T_{\\text{amb}}+R_{\\text{th}}P_{\\text{chip}}\\) | K |
| \\(N_{\\max}\\) | servidores máximos no alimentador | \\(\\lfloor P_{\\text{feed}}/(s\\,P_{\\text{chip}}\\,\\mathrm{PUE})\\rfloor\\) | servidores |

### Hipóteses

- **H1 (térmico):** regime permanente linear
  \\(T_j=T_{\\text{amb}}+R_{\\text{th}}P_{\\text{chip}}\\), sem limite de
  corrente de fuga nem dependência de temperatura de \\(R_{\\text{th}}\\).
- **H2 (elétrico):** fator de potência unitário, \\(I=P_{\\text{total}}/V\\);
  o alimentador limita \\(P_{\\text{total}}\\le P_{\\text{feed}}=10.000\\) W.
- **H3 (mecanismo):** o chip eficiente consome 60 W e o resfriamento líquido
  entrega \\(\\mathrm{PUE}=1{,}05\\); ambos são parâmetros do modelo.
- **H4 (escopo):** os tetos físicos (junção a 85 °C e alimentador de
  10 kW/240 V) permanecem; a classificação não afirma violação de
  conservação de energia.

### Valores exatos da cena

- \\(P_{\\text{chip},\\max}=240\\) W.
- Baseline: \\(T_j=360{,}65\\) K; IT \\(=21.000\\) W; total \\(=31.500\\) W;
  \\(I=131{,}25\\) A; \\(N_{\\max}=13\\).
- Mecanismo: \\(T_j=313{,}15\\) K (margem 45 K); IT \\(=5.040\\) W; total
  \\(=5.292\\) W; \\(I=22{,}05\\) A; \\(N_{\\max}=79\\).
- Ganho \\(=79/13\\approx6{,}076923076923077\\); utilização
  \\(=5.292/10.000=0{,}5292\\); economia \\(=26.208\\) W \\(=0{,}832\\) do
  total; razão de refrigeração \\(=(31.500-21.000)/(5.292-5.040)=125/3\\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo térmico/elétrico, pisos inteiros, hipóteses e custos |
| L2 | `verify_symbolic.py` | SymPy/Z3: 240 W, 360,65/313,15 K, 21000/31500/5040/5292 W, piso 13/79, ganho e frações |
| L3 | `verify_numeric.py` | mpmath 130 dps + `mpmath.iv` + dupla via; 16 bits Axia vs refs |
| L4 | `verify_adversarial.py` | ≥3.400 casos com seed: térmico, alimentador, pisos inteiros e melhorias |
| L5 | `verify_axia.py` | `axia/testes/b0015_power_wall.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 31500→5292 W, 13→79 servidores, 83,2% poupado |
| L7 | `verify_regression.py` | Regressão global e auditoria independente (fora deste dossiê) |

## Mecanismo

`axia/testes/b0015_power_wall.ax` calcula em Axia real o limite térmico
\\(P_{\\text{chip},\\max}=240\\) W, as temperaturas de junção baseline e de
mecanismo, potências IT e totais, correntes, pisos inteiros de servidores
(13 e 79 com verificação dos vizinhos 14/80), ganho, utilização, economia e
razão de refrigeração. `src/mecanismo.ax` refaz o balanço energético do rack
de 42 servidores, confirma que o baseline viola tanto o limite térmico
(\\(T_j> T_{j,\\max}\\)) quanto o alimentador (\\(P_{\\text{total}}>10\\) kW)
e que o mecanismo respeita ambos com 52,92% de utilização e 45 K de margem.
O custo é honesto: o teto elétrico e o térmico continuam valendo; a melhoria
vem de menores perdas por chip (60 W) e de PUE 1,05 com resfriamento líquido.

### Classificação honesta

`VERIFIED_BROKEN`: a barreira de potência/energia elétrica para o rack de
42 servidores × 2 chips é quebrada de forma mensurável — o baseline de 250 W
e PUE 1,5 exige 31.500 W (3,15× o alimentador de 10 kW) e viola a junção
(360,65 K > 358,15 K), cabendo apenas 13 servidores; com chip de 60 W e
PUE 1,05 o mesmo rack consome 5.292 W (52,92% do alimentador, 22,05 A),
opera a 313,15 K (45 K de margem) e o piso sobe para 79 servidores
(6,0769×), poupando 26.208 W (83,2%). A classificação é honesta porque os
tetos físicos (alimentador de 10 kW/240 V e junção a 85 °C) não são violados
e os parâmetros do mecanismo (60 W e PUE 1,05) são explicitamente assumidos.
