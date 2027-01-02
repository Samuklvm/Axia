# B-0569 — Barreira de Raciocínio Multi-Documento (Lost Across Documents)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Raciocínio Multi-Documento (Lost Across Documents)

### Natureza da afirmação

Raciocinio multi-documento exige juntar documentos cujo total excede o contexto; a cobertura e min(1, budget/(docs*size)) e a recuperacao Axia amplia o orcamento.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| docs | documentos necessarios | docs >= 1 inteiro | documentos | 8 |
| size | tokens por documento | size > 0 | tokens | 2000 |
| budget | orcamento de contexto | budget > 0 | tokens | 8192 |
| escala | ampliacao Axia do orcamento | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ necessario = docs * size \]

\[ cobertura_base = min(1, budget / (docs * size)) \]

\[ cobertura_axia = min(1, (budget * escala) / (docs * size)) \]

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

O programa Axia calcula cobertura de 51.2% para 8 documentos de 2000 tokens com budget 8192. A recuperacao Axia quadruplica o budget efetivo: cobertura 100% (ganho 1.953x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
