# B-0019 — Sobrecarga de Alocação e Paginação GTT / Carve-Out em Memória Compartilhada CPU-iGPU

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Sobrecarga de Alocação e Paginação GTT / Carve-Out em Memória Compartilhada CPU-iGPU

### Natureza da afirmação

Em APUs, o carve-out fixo de VRAM e o pool GTT reservam parte da RAM do sistema, reduzindo a memória disponível para modelos e causando paginação quando o peso excede o espaço livre.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| total_gb | RAM total do sistema | total_gb > 0 | GB | 16 |
| carveout_gb | reserva fixa de VRAM (carve-out) | carveout_gb > 0 | GB | 2 |
| gtt_gb | pool GTT compartilhado | gtt_gb > 0 | GB | 4 |
| weights_gb | tamanho dos pesos do modelo | weights_gb > 0 | GB | 8 |
| gtt_axia | pool GTT dinâmico Axia | gtt_axia > 0 | GB | 1 |

### Equações e modelo

\[ disponivel = total_gb - carveout_gb - gtt_gb \]

\[ overhead_frac = (carveout_gb + gtt_gb) / total_gb \]

\[ headroom = total_gb - carveout_gb - gtt_gb - weights_gb \]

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

O programa Axia calcula 10 GB disponíveis de 16 GB (37.5% de overhead) e headroom de 2 GB para pesos de 8 GB. O mecanismo Axia encolhe o pool GTT de 4 GB para 1 GB dinamicamente, liberando 3 GB e triplicando o headroom para 5 GB.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
