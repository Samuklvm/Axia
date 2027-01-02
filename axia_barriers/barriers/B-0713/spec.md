# B-0713 — Colapso Posterior em VAEs e Colapso de Codebook em VQ-VAE

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso Posterior em VAEs e Colapso de Codebook em VQ-VAE

### Natureza da afirmação

Unidades latentes ativas crescem com a razao kl/kl_min: fracao = min(1, kl/kl_min); o anneal ciclico Axia amplia o kl efetivo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| kl | peso KL base | kl > 0 | nats | 0.5 |
| kl_min | KL minimo para unidades ativas | kl_min > 0 | nats | 4 |
| fator | ampliacao Axia do KL | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ ativas_base = min(1, kl / kl_min) \]

\[ ativas_axia = min(1, kl * fator / kl_min) \]

\[ kl_axia = kl * fator \]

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

O programa Axia calcula fracao ativa 0.125 com kl=0.5 e kl_min=4. O anneal Axia 4x ativa 0.5 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
