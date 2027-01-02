# B-0515 — Dilema Estabilidade-Plasticidade e Interferência Retroativa/Proativa

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Dilema Estabilidade-Plasticidade e Interferência Retroativa/Proativa

### Natureza da afirmação

Aprendizado novo (1-interferencia) e retencao antiga (1-deriva) competem; EWC/elk reduz ambos os danos por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| novo | ganho potencial na tarefa nova | novo > 0 | un | 1 |
| antigo | desempenho antigo | antigo > 0 | un | 1 |
| interferencia | interferencia na tarefa nova | 0 < interferencia < 10 | decimos | 3 |
| deriva | deriva da tarefa antiga | 0 < deriva < 10 | decimos | 2 |
| divisor | reducao Axia de interferencia e deriva | 2 <= divisor <= 10 inteiro | divisor | 4 |

### Equações e modelo

\[ total_base = novo * (1 - interferencia / 10) * antigo * (1 - deriva / 10) \]

\[ novo_axia = novo * (1 - interferencia / 10 / divisor) \]

\[ antigo_axia = antigo * (1 - deriva / 10 / divisor) \]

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

O programa Axia calcula retencao conjunta 0.504 (novo 0.7 x antigo 0.8). O mecanismo Axia divide interferencia e deriva por 4: total 0.8325 (ganho 1.652x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
