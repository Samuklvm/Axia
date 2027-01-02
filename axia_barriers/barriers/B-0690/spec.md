# B-0690 — Viés Posicional e de Ordem em ICL e LLM-as-a-Judge

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Viés Posicional e de Ordem em ICL e LLM-as-a-Judge

### Natureza da afirmação

Vies posicional desloca a preferencia do juiz de 0.5 para 0.5+bias/2; a media por troca de posicao Axia divide o desvio por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| vies | vies posicional base | vies > 0 | desvio | 0.3 |
| fator | reducao Axia do vies | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ desvio_base = vies \]

\[ desvio_axia = vies / fator \]

\[ prob_primeiro_base = 0.5 + vies / 2 \]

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

O programa Axia calcula desvio 0.3 e preferencia pelo primeiro 0.65. A troca de posicoes Axia reduz o desvio para 0.075 (preferencia 0.5375, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
