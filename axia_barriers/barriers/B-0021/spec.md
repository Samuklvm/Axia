# B-0021 — Gargalo de Barramento Chipset-CPU (DMI / FCH Link Saturation)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de Barramento Chipset-CPU (DMI / FCH Link Saturation)

### Natureza da afirmação

Periféricos (NVMe, USB, LAN, áudio) compartilham o link DMI entre chipset e CPU; quando a demanda agregada se aproxima da banda do link, filas e latência crescem.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| link_gbps | banda do link DMI 4.0 x4 | link_gbps > 0 | GB/s | 8 |
| nvme | tráfego NVMe | nvme > 0 | GB/s | 3.5 |
| usb | tráfego USB | usb > 0 | GB/s | 2.0 |
| lan | tráfego de rede | lan > 0 | GB/s | 1.2 |
| audio | tráfego de áudio/SATA | audio > 0 | GB/s | 0.5 |
| nvme_axia | tráfego NVMe com cache local Axia | nvme_axia > 0 | GB/s | 1.5 |

### Equações e modelo

\[ demanda = nvme + usb + lan + audio \]

\[ headroom = link_gbps - (nvme + usb + lan + audio) \]

\[ utilizacao = (nvme + usb + lan + audio) / link_gbps \]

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

O programa Axia soma 7.2 GB/s contra link de 8 GB/s: utilização 90% e folga de apenas 0.8 GB/s. O mecanismo Axia coloca cache local para o NVMe, reduzindo esse fluxo de 3.5 para 1.5 GB/s: utilização cai para 65% e a folga cresce 2.5x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.
