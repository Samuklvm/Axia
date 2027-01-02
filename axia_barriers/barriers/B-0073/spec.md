# B-0073 — Drenagem Exponencial de Bateria e Thermal Soak em Inferência Móvel Contínua

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Drenagem Exponencial de Bateria e Thermal Soak em Inferência Móvel Contínua

### Natureza da afirmação

Em inferência móvel sustentada, a potência contínua \(P\) aquece o SoC segundo
a lei térmica de primeira ordem até a temperatura de junção máxima \(T_{\max}\).
Se \(P R_{\text{th}} > T_{\max}-T_{\text{amb}}\), o limite é atingido em
\(t^* = -\tau \ln(1 - P_{\text{sus}}/P)\) e o controle térmico reduz a taxa.
Além disso, a corrente de descarga acima de \(I_{\text{ref}}\) reduz
exponencialmente a capacidade utilizável da bateria,
\(f(I) = e^{-\alpha (I - I_{\text{ref}})}\). A barreira é a combinação do soak
térmico com a drenagem exponencial: rodar continuamente no pico esgota a
bateria antes de concluir as tarefas.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(P\) | potência ativa (cenário: 8) | \(\mathbb{R}_{>0}\) | W |
| \(P_{\text{sus}}\) | potência sustentável \((T_{\max}-T_{\text{amb}})/R_{\text{th}}\) (6) | \([0,P]\) | W |
| \(R_{\text{th}}\) | resistência térmica (10) | \(\mathbb{R}_{>0}\) | K/W |
| \(\tau\) | constante térmica \(R_{\text{th}}C_{\text{th}}\) (400) | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{amb}}, T_{\max}\) | ambiente e limite (298,15 / 358,15) | \(\mathbb{R}\) | K |
| \(d\) | duty-cycle rajada+sono (0,70) | \((0,1]\) | — |
| \(N\) | tarefas de inferência (10000) | \(\mathbb{N}\) | tarefas |
| \(r\) | taxa de pico (10) | \(\mathbb{R}_{>0}\) | tarefas/s |
| \(V\) | tensão nominal (3,7) | \(\mathbb{R}_{>0}\) | V |
| \(I=P/V\) | corrente de descarga | \(\mathbb{R}_{>0}\) | A |
| \(\alpha, I_{\text{ref}}, E_0\) | 0,4 A\(^{-1}\), 1 A, 11000 J | \(\mathbb{R}_{>0}\) | — / A / J |
| \(f(I)\) | fração utilizável da bateria \(e^{-\alpha(I-I_{\text{ref}})}\) | \((0,1]\) | — |
| \(E_{\text{need}}\) | energia necessária \(N P/r = 8000\) | \(\mathbb{R}_{>0}\) | J |

### Equações e cenas exatas

\[
t^* = -\tau\ln\!\left(1-\frac{P_{\text{sus}}}{P}\right) = 400\ln 4
\approx 554{,}5177\ \text{s},\qquad
T_{\text{ss}}(d) = T_{\text{amb}} + d P R_{\text{th}}.
\]

Cena: \(P=8\) W, \(P_{\text{sus}}=6\) W, \(R_{\text{th}}=10\) K/W,
\(\tau=400\) s, \(T_{\text{ss}}^{\text{base}}=378{,}15\) K \(>358{,}15\) K.
Após \(t^*\), o baseline é limitado a \(7{,}5\) tarefas/s e conclui em
\(T_{\text{base}} \approx 1148{,}4941\) s. Com \(d=0{,}70\):
\(T_{\text{ss}}^{\text{Axia}} = 354{,}15\) K \(\le T_{\max}\). Correntes
\(I_{\text{base}} = 8/3{,}7 \approx 2{,}1622\) A e \(I_{\text{Axia}} = 5{,}6/3{,}7
\approx 1{,}5135\) A; fatores \(f_{\text{base}} \approx 0{,}62822\) e
\(f_{\text{Axia}} \approx 0{,}81432\). Capacidades utilizáveis: \(6910{,}42\) J
(baseline) e \(8957{,}49\) J (Axia); \(E_{\text{need}} = 8000\) J. O baseline
morre com défice de \(1089{,}58\) J; o mecanismo conclui com folga de
\(957{,}49\) J.

### Hipóteses

- **H1 (térmica de 1ª ordem):** \(T(t) = T_{\text{amb}} + P R_{\text{th}}
  (1-e^{-t/\tau})\); a potência média sustentável é \(P_{\text{sus}} =
  (T_{\max}-T_{\text{amb}})/R_{\text{th}}\).
- **H2 (drenagem exponencial):** a capacidade utilizável antes do corte cai
  como \(e^{-\alpha(I-I_{\text{ref}})}\) para corrente média \(I > I_{\text{ref}}\).
- **H3 (energia por tarefa):** cada tarefa consome \(P/r = 0{,}8\) J de energia
  dinâmica; o duty-cycle escala linearmente a taxa média sem custo extra.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo térmico/bateria, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy: \(t^*\), \(T_{\text{base}}\), \(f_{\text{Axia}}/f_{\text{base}}=e^{48/185}\); Z3: \(T_{\text{ss}}\) e margens |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via (série de Taylor vs `exp`); bits Axia |
| L4 | `verify_adversarial.py` | ≥1.300 casos aleatórios e fronteiras \(d=P_{\text{sus}}/P\) |
| L5 | `verify_axia.py` | `axia/testes/b0073_thermal_soak.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: folga 957,49 J vs défice –1089,58 J |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0073_thermal_soak.ax` implementa `ln_f64` (redução por potência
de 2 + série de `atanh` com soma compensada), `ln2_f64` e `exp_f64` (redução
por \(\ln 2\) + série de Taylor de 24 termos) no próprio código Axia. Calcula
\(t^*\), o tempo total baseline com throttle, os fatores exponenciais de
drenagem para as correntes contínua e duty-cycled, as capacidades utilizáveis e
as temperaturas de regime, afirmando todos os invariantes e imprimindo a linha
`BITS` determinística. `src/mecanismo.ax` repete as funções e verifica que o
duty-cycle \(d=0{,}70\) contém o soak (\(T_{\text{ss}}\le T_{\max}\)), reduz a
drenagem exponencial e deixa 957,49 J de folga. Tudo compilado e executado
pelo compilador nativo Axia.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a mudança de paradigma é sair da inferência
contínua em potência de pico para rajadas com sono (duty-cycle), alterando o
regime térmico e a corrente média de descarga. O custo é explícito: o tempo de
parede sobe de 1148,5 s para 1428,6 s, mas o baseline não conclui as 10000
tarefas com a bateria disponível, enquanto o mecanismo conclui com margem.
