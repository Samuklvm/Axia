# B-0617 — Parede de Memória de Parâmetros Totais vs Ativos em MoE

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Parede de Memória de Parâmetros Totais vs Ativos em MoE

### Natureza da afirmação

MoE guarda todos os P_total parametros mesmo usando so P_active: memoria = P_total*bytes; offload Axia dos experts inativos reduz a memoria residente.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| total | parametros totais | total > 0 | params | 1000000000 |
| active | parametros ativos | active > 0 | params | 100000000 |
| bytes | bytes por parametro | bytes > 0 | bytes | 2 |
| offload | reducao Axia dos inativos | 2 <= offload <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ residente_base = total * bytes \]

\[ residente_axia = (active + (total - active) / offload) * bytes \]

\[ razao_total_ativo = total / active \]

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

O programa Axia calcula memoria residente de 2 GB para 1B parametros totais e 100M ativos. O offload Axia dos inativos 4x reduz para 0.65 GB (economia 1.35 GB, ganho 3.077x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
