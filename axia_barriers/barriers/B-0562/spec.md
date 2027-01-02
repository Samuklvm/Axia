# B-0562 — Interferência de Endereçamento por Conteúdo em Memórias Diferenciáveis

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Interferência de Endereçamento por Conteúdo em Memórias Diferenciáveis

### Natureza da afirmação

Enderecamento por conteudo sofre crosstalk ~ M/d: a razao sinal-ruido e d/M e a ortogonalizacao Axia amplia a dimensao efetiva.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| d | dimensao das chaves | d >= 1 inteiro | dim | 128 |
| itens | itens na memoria | itens >= 1 inteiro | itens | 512 |
| escala | ampliacao Axia da dimensao | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ snr_base = d / itens \]

\[ snr_axia = (d * escala) / itens \]

\[ crosstalk_base = itens / d \]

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

O programa Axia calcula SNR 0.25 e crosstalk 4.0 com 512 itens em dimensao 128. O mecanismo Axia ortogonaliza em dimensao 512: SNR 1.0 e crosstalk 1.0 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
