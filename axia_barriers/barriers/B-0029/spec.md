# B-0029 — Gargalo de Largura de Barramento de Memória Estreito (64-bit / 128-bit Bus Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de Largura de Barramento de Memória Estreito (64-bit / 128-bit Bus Wall)

### Natureza da afirmação

Em barramento estreito de 64 bits, a banda é largura_bytes × taxa_GT/s × eficiência; decodificar modelos com milhões de parâmetros exige reler os pesos e fica limitado por essa banda.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| bus_bits | largura do barramento | bus_bits > 0 | bits | 64 |
| rate_gt | taxa por pino | rate_gt > 0 | GT/s | 4.8 |
| eff | eficiência | 0 < eff <= 1 | — | 0.85 |
| bytes_token | bytes de pesos lidos por token (7B int16) | bytes_token > 0 | bytes | 14000000000 |

### Equações e modelo

\[ bw_narrow = bus_bits / 8 * rate_gt * eff \]

\[ bw_wide = 2 * bus_bits / 8 * rate_gt * eff \]

\[ tokens_narrow = bus_bits / 8 * rate_gt * eff * 1000000000 / bytes_token \]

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

O programa Axia calcula 32.64 GB/s em 64 bits (a 4.8 GT/s, 85%) e apenas 2.331 tokens/s na decodificação de 14 GB por token. O mecanismo Axia dobra o barramento para 128 bits: 65.28 GB/s e 4.663 tokens/s (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
