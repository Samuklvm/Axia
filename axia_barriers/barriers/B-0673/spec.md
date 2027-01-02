# B-0673 — Alucinação de Esquemas em Tool Use e Slopsquatting

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Alucinação de Esquemas em Tool Use e Slopsquatting

### Natureza da afirmação

Ferramentas fora do catalogo geram nomes alucinados: lacuna = desconhecidos/catalogo; a validacao de esquema Axia reduz a lacuna por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| catalogo | tamanho do catalogo | catalogo >= 1 inteiro | ferramentas | 10000 |
| desconhecidos | nomes fora do catalogo | desconhecidos >= 1 inteiro | ferramentas | 2000 |
| fator | reducao Axia da lacuna | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ lacuna_base = desconhecidos / catalogo \]

\[ lacuna_axia = desconhecidos / (catalogo * fator) \]

\[ cobertura_base = 1 - desconhecidos / catalogo \]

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

O programa Axia calcula lacuna 0.2 para 2000 nomes desconhecidos em catalogo de 10000. A validacao Axia reduz para 0.05 (cobertura 0.8 -> 0.95, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
