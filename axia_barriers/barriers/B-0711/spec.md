# B-0711 — Parede de Taxa de Quadros em Tokenizadores Neurais de Áudio e Perda de Prosódia

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Parede de Taxa de Quadros em Tokenizadores Neurais de Áudio e Perda de Prosódia

### Natureza da afirmação

Eventos exigem eventos*quadros_evento Hz e o tokenizador oferece taxa_disponivel: cobertura = min(1, taxa/necessario); o upsampling Axia amplia a taxa por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| taxa | taxa de quadros disponivel | taxa >= 1 inteiro | Hz | 50 |
| eventos | eventos por segundo | eventos >= 1 inteiro | eventos/s | 100 |
| quadros_evento | quadros por evento | quadros_evento >= 1 inteiro | quadros | 2 |
| fator | ampliacao Axia da taxa | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ necessario = eventos * quadros_evento \]

\[ cobertura_base = min(1, taxa / (eventos * quadros_evento)) \]

\[ cobertura_axia = min(1, taxa * fator / (eventos * quadros_evento)) \]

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

O programa Axia calcula cobertura 0.25 com taxa 50 Hz e 200 Hz necessarios. O upsampling Axia 4x atinge 200 Hz e cobertura 1.0 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
