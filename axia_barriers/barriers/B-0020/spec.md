# B-0020 — Orçamento Térmico e de Potência Compartilhado CPU-iGPU no Mesmo Die (Shared Package Power Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Orçamento Térmico e de Potência Compartilhado CPU-iGPU no Mesmo Die (Shared Package Power Wall)

### Natureza da afirmação

CPU e iGPU no mesmo die dividem o TDP do pacote: se a soma das potências P_cpu+P_igpu excede P_tdp, o escalonador reduz frequências aplicando fator de throttle P_tdp/(P_cpu+P_igpu).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| tdp | orçamento térmico do pacote | tdp > 0 | W | 65 |
| cpu_p | potência pedida pela CPU | cpu_p > 0 | W | 50 |
| igpu_p | potência pedida pela iGPU | igpu_p > 0 | W | 25 |
| cpu_axia | potência da CPU com eficiência Axia | cpu_axia > 0 | W | 30 |

### Equações e modelo

\[ p_soma = cpu_p + igpu_p \]

\[ margem = tdp - (cpu_p + igpu_p) \]

\[ carga = (cpu_p + igpu_p) / tdp \]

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

O programa Axia calcula soma de 75 W contra TDP de 65 W: carga 1.1538, margem negativa de -10 W e throttle de 0.8667 (perda de 13.3% de frequência). O mecanismo Axia reduz a potência da CPU para 30 W, somando 55 W e eliminando o throttle (fator 1.0).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
