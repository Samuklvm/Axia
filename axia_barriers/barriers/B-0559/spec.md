# B-0559 — Limite de Horizonte Efetivo em Modelos Híbridos Atenção-SSM

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Horizonte Efetivo em Modelos Híbridos Atenção-SSM

### Natureza da afirmação

Modelos hibridos combinam janela local W com resumo SSM: o horizonte efetivo cresce por fator F; a cobertura e min(1, W*F/C).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| janela | janela de atencao | janela > 0 | tokens | 4096 |
| contexto | contexto total | contexto > 0 | tokens | 100000 |
| fator | amplificacao SSM do horizonte | 2 <= fator <= 32 inteiro | fator | 8 |

### Equações e modelo

\[ cobertura_atencao = min(1, janela / contexto) \]

\[ cobertura_hibrida = min(1, (janela * fator) / contexto) \]

\[ ganho = min(1, (janela * fator) / contexto) / min(1, janela / contexto) \]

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

O programa Axia calcula cobertura de atencao pura de 4.1% com janela 4096 em contexto 100k. O hibrido com SSM fator 8 cobre 32.8% (ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
