# B-0018 — Contenção do Controlador de Memória Integrado em APUs (IMC Arbitration Bottleneck)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Contenção do Controlador de Memória Integrado em APUs (IMC Arbitration Bottleneck)

### Natureza da afirmação

Em APUs, CPU, iGPU e aceleradores disputam o controlador de memória integrado (IMC). A contenção degrada a banda efetiva de cada mestre por um fator de arbitragem 1/(1+k*(n-1)).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| bw_raw | banda bruta do IMC | bw_raw > 0 | GB/s | 50.0 |
| masters | mestres concorrendo (CPU, iGPU, ISP, display) | masters >= 1 inteiro | — | 4 |
| k | coeficiente de contenção por mestre | 0 < k <= 1 | — | 0.15 |
| k_axia | contenção com QoS/prioridade Axia | 0 < k_axia <= 1 | — | 0.04 |

### Equações e modelo

\[ bw_efetivo = bw_raw / (1 + k * (masters - 1)) \]

\[ share = bw_raw / (1 + k * (masters - 1)) / masters \]

\[ perda = bw_raw - bw_raw / (1 + k * (masters - 1)) \]

### Hipóteses

- **H1:** As variáveis e saídas pertencem aos domínios declarados na tabela.
- **H2:** A aritmética é exata em Q para a derivação simbólica e avaliada em precisão arbitrária (≥100 dígitos) no nível numérico.
- **H3:** O programa Axia reproduz o modelo com aritmética f64 determinística e asserções de faixa.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, domínios, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | Derivação simbólica SymPy + provas SMT Z3 |
| L3 | `verify_numeric.py` | mpmath ≥100 dps, `mpmath.iv` e dupla via (mpmath vs Fraction exata) |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios/fronteira com seed fixa contra invariantes |
| L5 | `verify_axia.py` | Programa Axia real compilado pelo compilador nativo e executado com asserções |
| L6 | `benchmark_axia.py` | Tipo A determinístico: bits f64 reais vs referência mpmath de 100 dígitos, 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, paridade PT/EN, barreiras anteriores |

## Mecanismo

O programa Axia calcula 32.89 GB/s efetivos de 50 GB/s com 4 mestres e k=0.15 (perda de 17.11 GB/s), dividindo 8.22 GB/s por mestre. O mecanismo Axia aplica QoS e escalonamento por prioridade reduzindo k para 0.04: 43.86 GB/s efetivos, ganho de 1.3333x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
