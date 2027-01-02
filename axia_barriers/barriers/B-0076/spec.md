# B-0076 — Limite de Janela em Núcleos In-Order (Cortex-A5x / Atom Stall Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Limite de Janela em Núcleos In-Order (Cortex-A5x / Atom Stall Wall)

### Natureza da afirmação

Núcleos in-order (Cortex-A5x, Intel Atom) só conseguem sobrepor um número
limitado \(W\) de cargas independentes em voo (janela/MSHR). Com latência de
memória \(L\) ciclos e \(c\) ciclos de computo por elemento, um laço ingênuo
que carrega e usa o dado imediatamente paga \(L+c\) por elemento. Bloqueando o
laço em grupos de \(W\) cargas independentes, o custo por bloco cai para
\(L+Wc\). O teto imposto pelo hardware é \(nL/W\) ciclos: nenhum agendamento
pode ultrapassar a janela; a barreira é o desperdício de janela no código
ingênuo, não a existência do limite.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(n\) | elementos processados (4096) | \(\mathbb{N}\) | elementos |
| \(W\) | largura da janela de cargas (4) | \(\mathbb{N}_{\ge1}\) | cargas em voo |
| \(L\) | latência de memória (100) | \(\mathbb{N}_{\ge1}\) | ciclos |
| \(c\) | ciclos de computo por elemento (5) | \(\mathbb{N}_{\ge1}\) | ciclos |
| \(C_{\text{base}}\) | \(n(L+c) = 430080\) | \(\mathbb{N}\) | ciclos |
| \(C_{\text{Axia}}\) | \((n/W)(L+Wc) = 122880\) | \(\mathbb{N}\) | ciclos |
| \(C_{\min}\) | teto da janela \(nL/W = 102400\) | \(\mathbb{R}_{>0}\) | ciclos |
| \(S\) | ganho \(C_{\text{base}}/C_{\text{Axia}} = 3{,}5\) | \(\mathbb{R}_{\ge1}\) | — |
| \(\eta\) | eficiência \(C_{\min}/C_{\text{Axia}} = 5/6\) | \((0,1]\) | — |
| \(\text{IPC}_{\text{base}}, \text{IPC}_{\text{Axia}}\) | \(1/105\) e \(1/30\) | \(\mathbb{R}_{>0}\) | elem/ciclo |

### Equações e cenas exatas

\[
C_{\text{base}} = n(L+c),\qquad
C_{\text{Axia}} = \frac{n}{W}(L+Wc) = \frac{nL}{W} + nc,\qquad
S = \frac{W(L+c)}{L+Wc}.
\]

Cena: \(n=4096\), \(W=4\), \(L=100\), \(c=5\). \(C_{\text{base}} = 430080\)
ciclos; \(C_{\text{Axia}} = 1024\times120 = 122880\) ciclos; \(S = 3{,}5\).
Teto da janela \(C_{\min}=4096\times100/4=102400\) ciclos; a solução fica a
fator \(1{,}2\) do teto (\(\eta=5/6=0{,}8333\)). \(\text{IPC}\) sobe de
\(1/105 \approx 0{,}009524\) para \(4/120 = 1/30 \approx 0{,}033333\).
A soma dos elementos \(x_i = i \bmod 13\) em 4096 itens é 24570 nas duas
versões.

### Hipóteses

- **H1:** o núcleo in-order não possui execução fora de ordem; até \(W\)
  cargas independentes podem ficar em voo e o uso de um dado espera sua carga.
- **H2:** a latência de memória \(L\) e o custo de computo \(c\) são constantes
  e o laço blocado emite as \(W\) cargas antes dos \(W\) usos.
- **H3:** o limite de janela \(W\) é físico do núcleo e não pode ser
  ultrapassado por software; o ganho máximo admissível é \(W\times\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo de janela, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy: \(C_{\text{Axia}} = C_{\min}+nc\) e \(S=3{,}5\); Z3: \(S\le W\) e \(C_{\text{Axia}}\ge C_{\min}\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via; bits f64 Axia |
| L4 | `verify_adversarial.py` | ≥1.300 casos aleatórios (\(n,W,L,c\)) e fronteiras \(W=1\), \(W=16\) |
| L5 | `verify_axia.py` | `axia/testes/b0076_inorder_window.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 430.080 → 122.880 ciclos, IPC 3,5× |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0076_inorder_window.ax` constrói uma lista real de 4096
elementos \(i \bmod 13\), soma elemento a elemento e também em blocos de
\(W=4\) cargas independentes, conferindo que a soma é idêntica (24570). Sobre
os contadores exatos calcula \(C_{\text{base}}\), \(C_{\text{Axia}}\), o teto
\(C_{\min}\), \(S=3{,}5\), \(\eta=5/6\) e os dois IPCs, afirma que o teto nunca
é violado e imprime `BITS`, `JANELA` e `AXIA-OK`. `src/mecanismo.ax` repete a
soma blocado com laço externo sobre 1024 blocos e laço interno de 4 cargas,
verificando 3,5× de ganho e respeito ao teto de janela. Compilado e executado
pelo Axia nativo.

### Classificação honesta

`VERIFIED_BROKEN`: a parede de stalls do código ingênuo é quebrada por
bloqueio/desenrolar até 3,5× (o teto de 4× da janela não é alcançado porque os
\(nc\) ciclos de computo são seriais no modelo). O limite físico \(W\) de
cargas em voo permanece e é explicitamente respeitado: \(C_{\text{Axia}}\ge
C_{\min}\).
