# B-0508 — Fenômeno de Grokking

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Fenômeno de Grokking

### Natureza da afirmação

Memorizacao ocorre em t_mem passos enquanto a generalizacao emerge em t_gen >> t_mem; a fracao de generalizacao no passo S e min(1,max(0,S-t_gen)/t_gen). Weight decay reduz t_gen.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| steps | passos de treino | steps > 0 | passos | 10000 |
| t_mem | tempo de memorizacao | t_mem > 0 | passos | 200 |
| t_gen | tempo de grokking | t_gen > 0 | passos | 6000 |
| wd_factor | aceleracao do weight decay Axia | 2 <= wd_factor <= 10 inteiro | divisor | 5 |

### Equações e modelo

\[ mem_frac = min(1, steps / t_mem) \]

\[ val_base = min(1, max(0, steps - t_gen) / t_gen) \]

\[ t_gen_axia = t_gen / wd_factor \]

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

O programa Axia calcula memorizacao completa em 200 passos, mas generalizacao vale 0.6667 em 10000 passos (t_gen=6000). Com weight decay acelerando 5x (t_gen=1200), a generalizacao atinge 1.0 (ganho 1.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
