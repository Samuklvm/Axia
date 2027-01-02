# B-0650 — Viés de Degeneração em Amostragem (Top-p Repetition vs Incoherence)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Viés de Degeneração em Amostragem (Top-p Repetition vs Incoherence)

### Natureza da afirmação

Top-p com massa p deixa cauda 1-p fora da amostra; o nucleo adaptativo Axia eleva p e reduz a cauda descartada por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| p | massa nuclear base | 0 < p < 1 | probabilidade | 0.8 |
| p_axia | massa nuclear Axia | 0 < p_axia <= 1 | probabilidade | 0.95 |

### Equações e modelo

\[ cauda_base = 1 - p \]

\[ cauda_axia = 1 - p_axia \]

\[ cobertura_base = p \]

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

O programa Axia calcula cauda descartada 0.2 com p=0.8. O nucleo adaptativo Axia com p=0.95 reduz a cauda para 0.05 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
