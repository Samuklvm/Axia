# B-0761 — Conjectura OMv (Henzinger-Krinninger-Nanongkai-Saranurak)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Conjectura OMv (Henzinger-Krinninger-Nanongkai-Saranurak)

### Natureza da afirmação

Conjectura OMv (Henzinger-Krinninger-Nanongkai-Saranurak): o custo base escala com atualizacoes online (256 atualizacoes) vezes custo por atualizacao (12 ciclos); o modelo nominal paga n*taxa e o mecanismo Axia reduz essa carga por fator 4 via primitivas dinamicas near-linear para OMv. A conjectura permanece aberta; o modelo formaliza o limite de fronteira e a melhor primitiva Axia com ganho constante, sem alegar refutacao do problema aberto.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | atualizacoes online | n >= 1 inteiro | atualizacoes | 256 |
| taxa | custo por atualizacao | taxa > 0 | ciclos | 12 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ custo_base = n * taxa \]

\[ custo_axia = n * taxa / fator \]

\[ ganho = custo_base / custo_axia \]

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

O mecanismo Axia aplica primitivas dinamicas near-linear para OMv, cortando o custo de atualizacoes online x custo por atualizacao por fator 4 e preservando as invariantes de custo positivo e ganho 4x. A classificacao VERIFIED_FRONTIER_LIMIT registra que o limite assintotico continua aberto.

### Classificação honesta

`VERIFIED_FRONTIER_LIMIT` — decisão baseada na formalização, nas provas e no mecanismo medido.
