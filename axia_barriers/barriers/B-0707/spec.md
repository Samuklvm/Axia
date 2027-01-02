# B-0707 — Alucinação Física, Deriva Temporal e Quebra de Permanência de Objetos em Vídeo Longo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Alucinação Física, Deriva Temporal e Quebra de Permanência de Objetos em Vídeo Longo

### Natureza da afirmação

Memoria visual com horizonte H cobre min(1, H/L) de um video de L quadros; a compressao Axia amplia o horizonte por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| horizonte | horizonte de memoria base | horizonte >= 1 inteiro | quadros | 32 |
| duracao | duracao do video | duracao >= 1 inteiro | quadros | 1024 |
| fator | ampliacao Axia do horizonte | 2 <= fator <= 16 inteiro | fator | 8 |

### Equações e modelo

\[ retencao_base = min(1, horizonte / duracao) \]

\[ retencao_axia = min(1, horizonte * fator / duracao) \]

\[ horizonte_axia = horizonte * fator \]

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

O programa Axia calcula retencao 0.03125 para H=32 e L=1024. A compressao Axia amplia o horizonte para 256: retencao 0.25 (ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
