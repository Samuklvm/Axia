# B-0618 — Interferência Pós-Fusão em Especialistas MoE e Falha OOD em Roteadores

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Interferência Pós-Fusão em Especialistas MoE e Falha OOD em Roteadores

### Natureza da afirmação

Especialistas fundidos interferem entre si: capacidade efetiva = 1+(E-1)(1-interf); o mecanismo Axia reduz a interferencia e amplia a capacidade efetiva.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| expertes | numero de especialistas | expertes >= 1 inteiro | especialistas | 8 |
| interferencia | interferencia base | 0 <= interferencia < 1 | fracao | 0.5 |
| interferencia_axia | interferencia Axia | 0 <= interferencia_axia < 1 | fracao | 0.125 |

### Equações e modelo

\[ eff_base = 1 + (expertes - 1) * (1 - interferencia) \]

\[ eff_axia = 1 + (expertes - 1) * (1 - interferencia_axia) \]

\[ perda_base = expertes - (1 + (expertes - 1) * (1 - interferencia)) \]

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

O programa Axia calcula capacidade efetiva 4.5 de 8 especialistas com interferencia 0.5. O mecanismo Axia reduz a interferencia para 0.125: capacidade 7.125 (ganho 1.583x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
