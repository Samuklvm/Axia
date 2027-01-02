# B-0745 — Aliasing (Serrilhamento Espectral), Vazamento Espectral e Fenômeno Picket-Fence na DFT

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Aliasing (Serrilhamento Espectral), Vazamento Espectral e Fenômeno Picket-Fence na DFT

### Natureza da afirmação

A largura de bin fs/N limita a resolucao e gera desvio delta*fs/N; o zero-padding/janela Axia divide a largura de bin por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| fs | taxa de amostragem | fs >= 1 inteiro | Hz | 48000 |
| amostras | tamanho da DFT base | amostras >= 1 inteiro | amostras | 1024 |
| delta | desalinhamento fracionario de bin | 0 < delta <= 0.5 | bins | 0.5 |
| fator | resolucao Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ largura_bin_base = fs / amostras \]

\[ largura_bin_axia = fs / (amostras * fator) \]

\[ desvio_base = delta * fs / amostras \]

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

O programa Axia calcula largura de bin 46.875 Hz e desvio 23.4375 Hz para fs=48000 e N=1024. A resolucao Axia 4x reduz para 11.71875 Hz (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
