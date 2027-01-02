# B-0702 — Teto de Resolução por Patchificação e Register Tokens em ViTs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Teto de Resolução por Patchificação e Register Tokens em ViTs

### Natureza da afirmação

Patchificacao gera T=(I/patch)^2 tokens e atencao T^2; o pooling/register Axia reduz tokens por fator e o custo quadratico por fator^2.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| imagem | lado da imagem | imagem >= 1 inteiro | pixels | 512 |
| patch | lado do patch | patch >= 1 inteiro | pixels | 16 |
| fator | reducao Axia de tokens | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ tokens_base = (imagem / patch) * (imagem / patch) \]

\[ tokens_axia = (imagem / patch) * (imagem / patch) / fator \]

\[ custo_base = ((imagem / patch) * (imagem / patch)) * ((imagem / patch) * (imagem / patch)) \]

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

O programa Axia calcula 1024 tokens e custo de atencao 1048576. A reducao Axia 4x gera 256 tokens e custo 65536 (ganho 16x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
