# B-0513 — Leis de Escala Empíricas (Chinchilla / Kaplan / Hestness / Henighan / Bahri / Sharma-Kaplan / Maloney / Bordelon / Kumar / Dettmers-Zettlemoyer / Snell / Clark-Ludziejewski MoE / Sardana-Frankle / Dohmatob / Broken Neural Scaling Laws / Epoch Degradation)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Leis de Escala Empíricas (Chinchilla / Kaplan / Hestness / Henighan / Bahri / Sharma-Kaplan / Maloney / Bordelon / Kumar / Dettmers-Zettlemoyer / Snell / Clark-Ludziejewski MoE / Sardana-Frankle / Dohmatob / Broken Neural Scaling Laws / Epoch Degradation)

### Natureza da afirmação

Leis de escala combinam perda irredutivel E, termo de parametros A/N e termo de dados B/D; o mecanismo Axia aloca N e D de forma balanceada.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| e_irr | perda irredutivel | e_irr > 0 | nats | 2 |
| a_coef | coeficiente de parametros | a_coef > 0 | nats*params | 100 |
| n_params | parametros do modelo | n_params > 0 | params | 1000 |
| b_coef | coeficiente de dados | b_coef > 0 | nats*tokens | 200 |
| d_tokens | tokens de treino | d_tokens > 0 | tokens | 100000 |
| fator_n | aumento Axia de parametros | 2 <= fator_n <= 10 inteiro | fator | 2 |
| fator_d | aumento Axia de dados | 2 <= fator_d <= 32 inteiro | fator | 8 |

### Equações e modelo

\[ perda_params = a_coef / n_params \]

\[ perda_dados = b_coef / d_tokens \]

\[ perda_total = e_irr + a_coef / n_params + b_coef / d_tokens \]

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

O programa Axia calcula perda total 2.102 com E=2, A/N=0.1 e B/D=0.002. O mecanismo Axia dobra parametros e octuplica tokens: perda 2.05025 (ganho 1.0252x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
