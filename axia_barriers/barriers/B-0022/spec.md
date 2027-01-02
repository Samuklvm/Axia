# B-0022 — Estrangulamento por Largura de Faixas PCIe x4 / x8 em Placas de Entrada

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Estrangulamento por Largura de Faixas PCIe x4 / x8 em Placas de Entrada

### Natureza da afirmação

A banda de uma placa PCIe é o produto do número de faixas pela taxa por faixa e eficiência de codificação; x4 estrangula cargas de GPU e x8 dobra a banda disponível.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| lanes | faixas PCIe (x4) | lanes >= 1 inteiro | faixas | 4 |
| lane_gbps | banda por faixa PCIe 3.0 | lane_gbps > 0 | GB/s | 0.985 |
| eff | eficiência de codificação 128b/130b | 0 < eff <= 1 | — | 0.98 |
| need_gbps | banda exigida pela GPU | need_gbps > 0 | GB/s | 6.0 |

### Equações e modelo

\[ bw4 = lanes * lane_gbps * eff \]

\[ bw8 = 2 * lanes * lane_gbps * eff \]

\[ fracoes4 = min(1, lanes * lane_gbps * eff / need_gbps) \]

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

O programa Axia calcula 3.861 GB/s em x4 contra 6 GB/s exigidos: apenas 64.35% da demanda e déficit de 2.139 GB/s. O mecanismo Axia usa x8 (7.722 GB/s), cobrindo 100% da demanda e eliminando o déficit.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
