# B-0741 — Barreira de Compressão de Imagens por Entropia Perceptual (Ballé)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Compressão de Imagens por Entropia Perceptual (Ballé)

### Natureza da afirmação

A entropia perceptual exige bits_por_pixel por pixel; a transformacao perceptual Axia divide a taxa de bits por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| pixels | numero de pixels | pixels >= 1 inteiro | pixels | 1048576 |
| bits_por_pixel | taxa base da imagem | bits_por_pixel > 0 | bits/pixel | 0.5 |
| fator | reducao Axia da taxa | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ bits_base = pixels * bits_por_pixel \]

\[ bits_axia = pixels * bits_por_pixel / fator \]

\[ bytes_base = pixels * bits_por_pixel / 8 \]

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

O programa Axia calcula 524288 bits (65536 bytes) com 1048576 pixels a 0.5 bpp. A transformacao Axia 4x reduz para 131072 bits (16384 bytes, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
