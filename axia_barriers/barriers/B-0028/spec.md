# B-0028 — Teto FMA Escalar/Vetorial na Ausência de Tensor / Matrix Cores Dedicados

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Teto FMA Escalar/Vetorial na Ausência de Tensor / Matrix Cores Dedicados

### Natureza da afirmação

O pico de FMA escalar/vetorial é núcleos × faixas × 2 FLOPs × frequência; tensor cores multiplicam esse teto ao executar matrizes por ciclo.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| cores | núcleos | cores >= 1 inteiro | — | 8 |
| lanes | faixas FMA f32 por núcleo | lanes > 0 | FLOPs/ciclo/núcleo | 16 |
| freq_ghz | frequência | freq_ghz > 0 | GHz | 3.0 |
| fma_ops | 2 FLOPs por FMA | fma_ops > 0 | FLOPs por FMA | 2 |
| tensor_macs | capacidade tensor por núcleo | tensor_macs > 0 | MACs/ciclo/núcleo | 2048 |

### Equações e modelo

\[ fma_gflops = cores * lanes * fma_ops * freq_ghz \]

\[ tensor_gflops = cores * tensor_macs * fma_ops * freq_ghz \]

\[ razao = (cores * tensor_macs * fma_ops * freq_ghz) / (cores * lanes * fma_ops * freq_ghz) \]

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

O programa Axia calcula 768 GFLOP/s de pico FMA (8 núcleos, 16 faixas, 2 FLOPs, 3 GHz) contra 49152 GFLOP/s tensor: apenas 1.5625% do pico tensor, razão de 128x. O mecanismo Axia usa tiles de matriz em tensor cores, fechando a lacuna de 128x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
