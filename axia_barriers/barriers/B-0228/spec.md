# B-0228 — Degradação de Desempenho em Sistemas de Arquivos Acima de 80% de Ocupação

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Degradação de Desempenho em Sistemas de Arquivos Acima de 80% de Ocupação

### Natureza da afirmação

Degradacao de Desempenho em Sistemas de Arquivos Acima de 80% de Ocupacao: a capacidade base de ocupacao limite e 80 % contra requisito de 100 %; o mecanismo Axia amplia a capacidade por fator 10 via reserva de espaco e alocacao por blocos.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| capacidade | ocupacao limite | capacidade >= 1 inteiro | % | 80 |
| requisito | ocupacao real | requisito >= 1 inteiro | % | 100 |
| fator | ampliacao Axia da capacidade | 2 <= fator <= 16 inteiro | fator | 10 |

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

O mecanismo Axia aplica reserva de espaco e alocacao por blocos, ampliando a capacidade ocupacao limite por fator 10 e elevando a cobertura contra o requisito de ocupacao real.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
