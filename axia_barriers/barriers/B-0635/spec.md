# B-0635 — Parede O(P^2)/O(P^3) de Otimização de Segunda Ordem e Instabilidade K-FAC / Shampoo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Parede O(P^2)/O(P^3) de Otimização de Segunda Ordem e Instabilidade K-FAC / Shampoo

### Natureza da afirmação

Otimizacao de segunda ordem plena guarda P^2 entradas de curvatura; o mecanismo Axia usa K-FAC/Shampoo em blocos e reduz a memoria por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| params | numero de parametros | params >= 1 inteiro | pesos | 10000 |
| fator | fator de blocagem Axia | 2 <= fator <= 256 inteiro | fator | 64 |

### Equações e modelo

\[ memoria_plena = params * params \]

\[ memoria_axia = params * params / fator \]

\[ compressao = (params * params) / (params * params / fator) \]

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

O programa Axia calcula 100.000.000 entradas de curvatura para P=10000. O K-FAC/Shampoo Axia com fator 64 reduz para 1.562.500 (ganho 64x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
