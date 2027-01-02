# B-0672 — Falha de Gerenciamento de Estado em Long-Horizon Tool Use

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Falha de Gerenciamento de Estado em Long-Horizon Tool Use

### Natureza da afirmação

Uso prolongado de ferramentas exige passos*tokens_passo de estado contra janela fixa; a sumarizacao hierarquica Axia comprime o estado por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| janela | janela de contexto | janela >= 1 inteiro | tokens | 8000 |
| passos | passos de ferramenta | passos >= 1 inteiro | passos | 100 |
| tokens_passo | tokens de estado por passo | tokens_passo >= 1 inteiro | tokens | 500 |
| fator | compressao Axia do estado | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ necessario_base = passos * tokens_passo \]

\[ necessario_axia = passos * tokens_passo / fator \]

\[ cobertura_base = min(1, janela / (passos * tokens_passo)) \]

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

O programa Axia calcula estado 50000 tokens contra janela 8000 (cobertura 0.16). A sumarizacao Axia 4x reduz para 12500 tokens (cobertura 0.64, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
