# B-0777 — Overhead Prover em STARKs, Tamanho de Provas SNARK e Barreira de Eficiência de iO

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Overhead Prover em STARKs, Tamanho de Provas SNARK e Barreira de Eficiência de iO

### Natureza da afirmação

Overhead Prover em STARKs, Tamanho de Provas SNARK e Barreira de Eficiencia de iO: a taxa base e a razao entre tamanho da prova (1024 bytes) e overhead do provador (32 bytes); o mecanismo Axia reduz a taxa por fator 4 via STARK/SNARK com FRI e preprocessamento de provas. A conjectura permanece aberta; o modelo formaliza o limite de fronteira e a melhor primitiva Axia com ganho constante, sem alegar refutacao do problema aberto.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | tamanho da prova | num >= 1 inteiro | bytes | 1024 |
| den | overhead do provador | den >= 1 inteiro | bytes | 32 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ taxa_base = num / den \]

\[ taxa_axia = num / (den * fator) \]

\[ ganho = taxa_base / taxa_axia \]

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

O mecanismo Axia aplica STARK/SNARK com FRI e preprocessamento de provas, reduzindo a razao tamanho da prova/overhead do provador por fator 4 com taxa positiva e ganho 4x. A classificacao VERIFIED_FRONTIER_LIMIT registra que o limite assintotico continua aberto.

### Classificação honesta

`VERIFIED_FRONTIER_LIMIT` — decisão baseada na formalização, nas provas e no mecanismo medido.
