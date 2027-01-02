# B-0648 — Limite de Aceitação em Decodificação Especulativa

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Aceitação em Decodificação Especulativa

### Natureza da afirmação

Decodificacao especulativa com aceitacao p rende 1+p+p^2+p^3 tokens por verificacao; o rascunho Axia eleva p e aumenta o rendimento.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| p | aceitacao base do rascunho | 0 < p < 1 | probabilidade | 0.7 |
| p_axia | aceitacao Axia do rascunho | 0 < p_axia < 1 | probabilidade | 0.9 |
| custo | tokens especulados por passo | custo >= 1 inteiro | verificacoes | 4 |

### Equações e modelo

\[ aceitos_base = 1 + p + p * p + p * p * p \]

\[ aceitos_axia = 1 + p_axia + p_axia * p_axia + p_axia * p_axia * p_axia \]

\[ rendimento_base = (1 + p + p * p + p * p * p) / custo \]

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

O programa Axia calcula 2.533 tokens aceitos por passo com p=0.7 e rendimento 0.633. O rascunho Axia p=0.9 aceita 3.439 tokens (rendimento 0.86, ganho 1.357x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
