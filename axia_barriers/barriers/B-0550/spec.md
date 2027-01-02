# B-0550 — Piso de Aproximação em Atenção de Baixo Posto (Linformer / Performer Floor)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Piso de Aproximação em Atenção de Baixo Posto (Linformer / Performer Floor)

### Natureza da afirmação

Atencao de baixo posto com rank r tem piso de erro de aproximacao (N-r)/N; o mecanismo Axia com rank dobrado reduz o piso.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | comprimento | n > 0 | tokens | 4096 |
| r | rank da aproximacao | r > 0 | rank | 128 |
| mult | expansao de rank Axia | 2 <= mult <= 8 inteiro | fator | 2 |

### Equações e modelo

\[ frac_rank = r / n \]

\[ piso_base = 1 - r / n \]

\[ piso_axia = 1 - (r * mult) / n \]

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

O programa Axia calcula piso de erro 0.96875 com rank 128 em 4096 tokens. O mecanismo Axia dobra o rank para 256: piso 0.9375 (ganho 1.033x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
