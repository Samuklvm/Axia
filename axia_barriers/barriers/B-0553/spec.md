# B-0553 — Limite de Memória de Estado Fixo (Recurrent / SSM State Bottleneck)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Memória de Estado Fixo (Recurrent / SSM State Bottleneck)

### Natureza da afirmação

O estado recorrente de tamanho fixo S cobre S/C do contexto C; ampliar o estado pelo mecanismo Axia reduz a perda de recuperacao.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| estado | slots de estado | estado > 0 | slots | 128 |
| contexto | contexto | contexto > 0 | tokens | 8192 |
| escala | ampliacao Axia do estado | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, estado / contexto) \]

\[ cobertura_axia = min(1, (estado * escala) / contexto) \]

\[ perda_base = 1 - min(1, estado / contexto) \]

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

O programa Axia calcula cobertura de 1.56% com estado 128 para contexto 8192. O mecanismo Axia quadruplica o estado: cobertura 6.25% (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
