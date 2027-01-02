# B-0060 — Pop-In e Fallback de Mipmaps sob Pouca VRAM (VRAM Eviction Thrashing)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Pop-In e Fallback de Mipmaps sob Pouca VRAM (VRAM Eviction Thrashing)

### Modelo quantitativo

Para uma textura \(W_0\times H_0\) com \(m+1\) níveis de mip e \(b\) bytes por
pixel, a cadeia completa é a série geométrica:

\[
C_{\text{chain}} = \sum_{k=0}^{m} \frac{W_0 H_0 b}{4^k}
= \frac{4}{3} S_0\left(1-4^{-(m+1)}\right), \qquad
C_{\text{tail}} = C_{\text{chain}} - S_0.
\]

Com \(N\) texturas visíveis, orçamento de VRAM \(V\), banda de barramento \(B\)
e cache de \(c=\lfloor V/C_{\text{chain}}\rfloor\) cadeias, uma varredura
cíclica de \(N>c\) tem distância de reuso \(N>c\), logo 0 acertos e
\(N C_{\text{chain}}\) bytes recarregados por quadro:

\[
t_{\text{reload}} = \frac{N\,C_{\text{chain}}}{B}, \qquad
s = \left\lfloor \frac{V - N C_{\text{tail}}}{S_0} \right\rfloor.
\]

Fixar a cauda de todas as texturas (\(N C_{\text{tail}}\le V\)) deixa \(s\)
slots para níveis base completos e zera recargas em regime estacionário.

### Variáveis, domínios e unidades

| Símbolo | Significado | Cenário | Unidade |
|---|---|---|---|
| \(W_0,H_0\) | base da textura | 4096 × 4096 | px |
| \(b\) | bytes por pixel RGBA8 | 4 | B/px |
| \(S_0\) | nível base | 67 108 864 | B |
| \(C_{\text{chain}}\) | cadeia de 13 níveis | 89 478 484 | B |
| \(C_{\text{tail}}\) | níveis 1..12 | 22 369 620 | B |
| \(N\) | texturas visíveis | 12 | — |
| \(V\) | orçamento VRAM | 536 870 912 | B |
| \(B\) | banda PCIe/sistema | \(8\times10^9\) | B/s |

### Hipóteses

- **H1:** a varredura cíclica de 12 texturas com cache de 6 cadeias falha em
  todas as referências (distância de reuso 12 > 6).
- **H2:** a cauda de mips é suficiente para renderizar em fallback (metade da
  resolução base, detalhe 0,5 em 2/3 das texturas).
- **H3:** uma troca isolada de nível base custa \(S_0/B=8{,}388608\) ms.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo, hipóteses e unidades |
| L2 | `verify_symbolic.py` | Série fechada da cadeia, 6/7 cadeias, 4/5 bases, \(t_{\text{reload}}\) via SymPy/Z3 |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via + bits f64 |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios de tamanhos, níveis e orçamentos |
| L5 | `verify_axia.py` | `axia/testes/b0060_mipmap_thrash.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A: 1 073 741 808 B/quadro (134,2 ms) → 0 B/quadro; fallback 8/12 a 0,5× |
| L7 | `verify_regression.py` | Regressão global e auditoria (camada externa) |

## Mecanismo

`axia/testes/b0060_mipmap_thrash.ax` soma a cadeia de mips em laço real
(13 níveis até 1×1, total 89 478 484 B), separa a cauda de 22 369 620 B e
conta por varredura quantas cadeias completas cabem em 512 MiB (6, com
536 870 904 B) e quantas bases cabem após fixar as 12 caudas (268 435 440 B;
restam 268 435 472 B → 4 bases, folga de 16 B). Calcula a recarga cíclica de
1 073 741 808 B/quadro, 134,217726 ms, 8,05× o quadro. `src/mecanismo.ax`
simula 3 quadros de varredura: política antiga 36 recargas, política nova 0
recargas (12 acertos de base + 24 acertos de cauda).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a política de residência muda a representação
residente (cauda de mips fixada + 4 bases) e elimina o thrashing (134,2 ms →
0 ms por quadro); o custo explícito é 8/12 texturas renderizadas em metade da
resolução (fallback de detalhe) e uma troca de 8,39 ms quando a visibilidade
muda.
