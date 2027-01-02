# B-0743 — Saturação de Precisão em Compressão com Perdas Iterativa (Generation Loss)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Saturação de Precisão em Compressão com Perdas Iterativa (Generation Loss)

### Natureza da afirmação

Cada geracao adiciona erro_geracao ao erro total: erro = geracoes*erro_geracao; o codec resiliente Axia reduz o erro por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| geracoes | geracoes de recompressao | geracoes >= 1 inteiro | geracoes | 20 |
| erro_geracao | erro por geracao base | erro_geracao > 0 | fracao/geracao | 0.02 |
| fator | reducao Axia do erro | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ erro_base = geracoes * erro_geracao \]

\[ erro_axia = geracoes * erro_geracao / fator \]

\[ retencao_base = 1 - geracoes * erro_geracao \]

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

O programa Axia calcula erro 0.4 (retencao 0.6) em 20 geracoes com erro 0.02. O codec Axia 4x reduz o erro para 0.1 (retencao 0.9, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
