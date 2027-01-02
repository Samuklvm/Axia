# B-0008 — Lei de Amdahl Térmica (Esmaeilzadeh et al.)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Lei de Amdahl Térmica (Esmaeilzadeh et al.)

### Natureza da afirmação

A Lei de Amdahl Térmica de Esmaeilzadeh et al. limita o número efetivo de núcleos pelo orçamento de potência: n_eff=P_tdp/P_core; o speedup térmico é 1/(s+(1-s)/n_eff).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| s | fração serial | 0 < s < 1 | — | 0.2 |
| p_tdp | orçamento térmico do chip | p_tdp > 0 | W | 100.0 |
| p_core | potência por núcleo ativo | p_core > 0 | W | 13.0 |

### Equações e modelo

\[ n_eff = p_tdp / p_core \]

\[ speedup = 1 / (s + (1 - s) / (p_tdp / p_core)) \]

\[ teto_serial = 1 / s \]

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

O programa Axia calcula n_eff=100/13=7.6923 núcleos ativos pela potência, o speedup térmico 3.2211 (teto serial 5) e verifica que n_eff*p_core=P_tdp e speedup<=n_eff. O mecanismo Axia reduz a potência por núcleo pela metade via técnica de baixo consumo, dobrando n_eff para 15.3846 e o speedup para 4.24.

### Laço de verificação

O laço soma 8 núcleos de p_core=13 W; o total de 104 W excede o TDP de 100 W, confirmando o teto n_eff=7.6923.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
