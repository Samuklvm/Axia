# B-0031 — Desgaste Prematuro de TBW em SSDs sob Offloading e Swapping Contínuo de IA

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Desgaste Prematuro de TBW em SSDs sob Offloading e Swapping Contínuo de IA

### Natureza da afirmação

Offloading de modelos grava pesos/ativadores no SSD a cada token. Com modelo de \(S\)
bytes, fração \(f\) reescrita por token, taxa \(T\) tokens/s e amplificação de escrita
\(WA\), a taxa de escrita NAND e a vida útil contra o TBW são

\[
\dot W_{\text{host}} = f S T,\qquad
\dot W_{\text{nand}} = f S T\cdot WA,\qquad
\text{vida} = \frac{\text{TBW}}{\dot W_{\text{nand}}},
\qquad
\text{DWPD} = \frac{\dot W_{\text{nand}}\cdot 86400}{10^{12}}.
\]

Quantizar para 4 bits reduz \(S\) por 16; se o modelo quantizado cabe na RAM, a inferência
é somente leitura e não há escrita de swap em regime.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | tamanho do modelo f64 (32 GiB \(=34\,359\,738\,368\) B) | \(\mathbb{R}_{>0}\) | B |
| \(f\) | fração reescrita por token (0,5) | \([0,1]\) | — |
| \(T\) | taxa de tokens (10 tok/s) | \(\mathbb{R}_{>0}\) | tok/s |
| \(WA\) | amplificação de escrita (2,5) | \(\mathbb{R}_{>0}\) | — |
| \(\text{TBW}\) | resistência do SSD (600 TB \(=6\times10^{14}\) B) | \(\mathbb{R}_{>0}\) | B |
| \(S_q\) | modelo int4 \(=S/16\) | \(\mathbb{R}_{>0}\) | B |
| \(R_{\text{ram}}\) | RAM disponível (8 GiB) | \(\mathbb{R}_{>0}\) | B |

### Hipóteses

- **H1:** cada token reescreve \(fS=16\) GiB no caminho de offload.
- **H2:** a NAND recebe \(WA\) vezes os bytes do host; TBW é orçamento total de bytes NAND.
- **H3:** pesos int4 residentes são lidos, nunca gravados, durante a inferência.

### Cenário exato

- \(\dot W_{\text{host}}=16\,\text{GiB}\times10=160\) GiB/s; \(\dot W_{\text{nand}}=400\) GiB/s.
- Vida \(=6\times10^{14}/(400\cdot2^{30})=1\,396{,}98\) s \(=0{,}38805\) h \(=23{,}283\) min
  (com \(WA=1\): 3 492,46 s). Consumo token a token: 13 970 tokens.
- Diário: \(3{,}71085\times10^{16}\) B/dia \(=37\,108{,}5\) TB/dia \(=37\,108{,}5\) DWPD,
  ou 112 450× o rating de 0,33 DWPD de um SSD de 1 TB; vida \(=0{,}01617\) dia.
- Mecanismo: \(S_q=2\) GiB \(\le 8\) GiB (sobram 6 GiB); offload escreveria
  1 440 000 GiB/h \(=720\,000\times\) a instalação única de 2 GiB; o TBW suportaria
  279 620 instalações completas.

## Mecanismo

`axia/testes/b0031_tbw_wear.ax` calcula taxas, vida em segundos/horas/minutos, consumo
diário, DWPD, excesso sobre o rating, tamanho int4, sobra de RAM, escritas por hora e
razão contra a instalação, rodando um laço token a token até esgotar o TBW e um laço do
mecanismo com zero escrita de swap; fixa 19 grandezas em bits f64. `src/mecanismo.ax`
repete \(S_q=2\) GiB e a razão 720 000×. A pegada de RAM e o custo de quantização são
explícitos.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, equações de desgaste, hipóteses e cenário |
| L2 | `verify_symbolic.py` | SymPy/Z3: taxas 160/400 GiB/s, vida \(6\times10^{14}/(400\cdot2^{30})\), DWPD, razão 720 000, \(S_q=S/16\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + intervalo + dupla via e bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios/fronteira de TBW, WA e taxas |
| L5 | `verify_axia.py` | `b0031_tbw_wear.ax` e `src/mecanismo.ax` compilados/executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 3 execuções idênticas, bits f64 vs mpmath 100 dps |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: o offload contínuo esgota 600 TBW em 23,3 minutos; a Axia
muda a representação para pesos int4 somente leitura residentes em RAM (2 GiB de 8 GiB),
zerando a escrita de swap em regime e reduzindo as escritas a uma instalação única
(720 000× menos bytes por hora), sem esconder os 2 GiB de RAM ocupados.
