# B-0541 — Erro de Arredondamento em Atenção com Mantissa Inferior a log N Bits

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Erro de Arredondamento em Atenção com Mantissa Inferior a log N Bits

### Natureza da afirmação

Somar N termos com mantissa m bits acumula erro ~N/2^m; se 2^m < N o erro ultrapassa o limiar de tolerancia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | numero de somas | n >= 1 inteiro | termos | 4096 |
| niveis | 2^m niveis da mantissa base | niveis > 0 | niveis | 4096 |
| niveis_axia | niveis com acumulador Axia | niveis_axia > 0 | niveis | 16384 |
| tol | tolerancia de erro | tol > 0 | un | 1 |

### Equações e modelo

\[ erro_base = n / niveis \]

\[ erro_axia = n / niveis_axia \]

\[ razao_precisao = niveis_axia / niveis \]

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

O programa Axia calcula erro 1.0 para N=4096 com mantissa de 4096 niveis (folga 1.0 no limiar). O mecanismo Axia usa acumulador de 16384 niveis: erro 0.25 (folga 0.25, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
