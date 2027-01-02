# B-0679 — Sufixos Adversariais Universais e Transferência de Jailbreak

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Sufixos Adversariais Universais e Transferência de Jailbreak

### Natureza da afirmação

Sufixo adversarial longo eleva o sucesso a (a*L)/(1+a*L); o filtro Axia reduz a forca efetiva do sufixo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| forca | forca por token base | forca > 0 | 1/token | 0.1 |
| comprimento | comprimento do sufixo | comprimento >= 1 inteiro | tokens | 20 |
| fator | reducao Axia do sufixo | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ sucesso_base = (forca * comprimento) / (1 + forca * comprimento) \]

\[ sucesso_axia = (forca * comprimento / fator) / (1 + forca * comprimento / fator) \]

\[ comprimento_efetivo = comprimento / fator \]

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

O programa Axia calcula sucesso 0.667 com forca 0.1 e 20 tokens. O filtro Axia reduz o sufixo por 4: sucesso 0.333 (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
