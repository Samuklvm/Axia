# B-0703 — Degradação de Leitura de Texto Denso em VLMs (OCR Resolution Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Degradação de Leitura de Texto Denso em VLMs (OCR Resolution Wall)

### Natureza da afirmação

Texto denso exige chars*cell pixels contra resolucao^2 disponivel; o tiling de alta resolucao Axia amplia os pixels por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| resolucao | lado da imagem base | resolucao >= 1 inteiro | pixels | 512 |
| chars | caracteres de texto denso | chars >= 1 inteiro | caracteres | 2000 |
| cell | pixels necessarios por caractere | cell >= 1 inteiro | pixels | 256 |
| fator | ampliacao Axia dos pixels | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, resolucao * resolucao / (chars * cell)) \]

\[ cobertura_axia = min(1, resolucao * resolucao * fator / (chars * cell)) \]

\[ pixels_necessarios = chars * cell \]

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

O programa Axia calcula cobertura 0.512 com 512x512 pixels para 2000 chars (512000 pixels necessarios). O tiling Axia 4x cobre 1.0 (ganho 1.953x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
