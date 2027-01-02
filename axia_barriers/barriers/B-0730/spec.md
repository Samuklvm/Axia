# B-0730 — Parede de RAM de Dicionário em Compressão de Janela Gigante (LZMA / Zstd Memory Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Parede de RAM de Dicionário em Compressão de Janela Gigante (LZMA / Zstd Memory Wall)

### Natureza da afirmação

O dicionario consome memoria_multiplicador vezes seu tamanho; o formato comprimido Axia multiplica a capacidade efetiva de dicionario por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| dicionario | tamanho do dicionario desejado | dicionario >= 1 inteiro | MB | 1024 |
| multiplicador | consumo de RAM por MB de dicionario | multiplicador >= 1 inteiro | x | 10 |
| limite | orcamento de RAM disponivel | limite >= 1 inteiro | MB | 256 |
| fator | compacidade Axia da RAM | 2 <= fator <= 16 inteiro | fator | 8 |

### Equações e modelo

\[ capacidade_base = limite / multiplicador \]

\[ capacidade_axia = limite * fator / multiplicador \]

\[ cobertura_base = min(1, capacidade_base / dicionario) \]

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

O programa Axia calcula capacidade 25.6 MB para 256 MB de RAM e dicionario 1024 MB (cobertura 0.025). A compressao Axia 8x amplia a capacidade para 204.8 MB (cobertura 0.2, ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
