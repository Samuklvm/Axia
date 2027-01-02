# B-0537 — Congelamento de Entropia de Atenção por Escala de Temperatura

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Congelamento de Entropia de Atenção por Escala de Temperatura

### Natureza da afirmação

Temperatura baixa congela a entropia e colapsa a atencao em poucos tokens: eff = 1 + (S-1)/(1+10/T); o mecanismo Axia ajusta T para preservar entropia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| s | tokens disponiveis | s > 1 | tokens | 1000 |
| t10 | temperatura T em decimos | t10 > 0 | decimos | 1 |
| fator_axia | aumento Axia de temperatura | 2 <= fator_axia <= 20 inteiro | fator | 5 |

### Equações e modelo

\[ eff_base = 1 + (s - 1) / (1 + 10 / t10) \]

\[ eff_axia = 1 + (s - 1) / (1 + 10 / (t10 * fator_axia)) \]

\[ colapso_base = (s - (1 + (s - 1) / (1 + 10 / t10))) / s \]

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

O programa Axia calcula eff=91.8 de 1000 tokens com T=0.1 (colapso 90.8%). O mecanismo Axia eleva a temperatura para 0.5: eff=167 e colapso 83.3% (ganho 1.82x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
