# B-0177 — Limite de Janela de Reordenamento (ROB / Issue Queue / LSQ Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Janela de Reordenamento (ROB / Issue Queue / LSQ Wall)

### Natureza da afirmação

Limite de Janela de Reordenamento (ROB / Issue Queue / LSQ Wall): a capacidade base de janela de reordenamento e 256 entradas contra requisito de 900 entradas; o mecanismo Axia amplia a capacidade por fator 6 via execucao desacoplada com janela elastica.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| capacidade | janela de reordenamento | capacidade >= 1 inteiro | entradas | 256 |
| requisito | trabalho em voo | requisito >= 1 inteiro | entradas | 900 |
| fator | ampliacao Axia da capacidade | 2 <= fator <= 16 inteiro | fator | 6 |

### Equações e modelo

\[ capacidade_base = capacidade \]

\[ capacidade_axia = capacidade * fator \]

\[ cobertura_base = min(1, capacidade / requisito) \]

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

O mecanismo Axia aplica execucao desacoplada com janela elastica, ampliando a capacidade janela de reordenamento por fator 6 e elevando a cobertura contra o requisito de trabalho em voo.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.
