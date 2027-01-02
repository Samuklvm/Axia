# B-0573 — Perda em Cascata por Sumarização Recursiva de Histórico

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Perda em Cascata por Sumarização Recursiva de Histórico

### Natureza da afirmação

Sumarizacao recursiva em 5 niveis retem rho^5 da informacao; melhorar a retencao por nivel pelo mecanismo Axia eleva a retencao final.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| rho | retencao por sumarizacao base | 0 < rho < 100 | percentual | 90 |
| rho_axia | retencao por nivel Axia | 0 < rho_axia <= 100 | percentual | 96 |

### Equações e modelo

\[ retencao_base = (rho / 100) * (rho / 100) * (rho / 100) * (rho / 100) * (rho / 100) \]

\[ retencao_axia = (rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100) \]

\[ perda_base = 1 - (rho / 100) * (rho / 100) * (rho / 100) * (rho / 100) * (rho / 100) \]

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

O programa Axia calcula retencao de 0.5905 apos 5 sumarizacoes com rho=90%. O mecanismo Axia melhora rho para 96%: retencao 0.8154 (ganho 1.381x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
