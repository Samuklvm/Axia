# B-0747 — Efeito Penhasco (Cliff Effect)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Efeito Penhasco (Cliff Effect)

### Natureza da afirmação

Queda abrupta: erro = max(0, 1 - snr/limiar); o limiar Axia dividido por fator suaviza o penhasco e reduz o erro.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| snr | relacao sinal-ruido | snr > 0 | dB | 10 |
| limiar | limiar de queda base | limiar > 0 | dB | 20 |
| fator | reducao Axia do limiar | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ limiar_axia = limiar / fator \]

\[ erro_base = max(0, 1 - snr / limiar) \]

\[ erro_axia = max(0, 1 - snr / limiar_axia) \]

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

O programa Axia calcula erro 0.5 com snr=10 e limiar=20. O limiar Axia reduzido para 5 elimina o penhasco: erro 0.0 (melhora 0.5).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
