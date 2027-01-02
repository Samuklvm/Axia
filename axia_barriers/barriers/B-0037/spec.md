# B-0037 — Latência de Carregamento a Frio de Modelos Multi-Gigabyte do Disco (Cold Load Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Latência de Carregamento a Frio de Modelos Multi-Gigabyte do Disco (Cold Load Wall)

### Natureza da afirmação

Um modelo de \(S\) bytes em \(L\) camadas iguais, sem cache de páginas quente,
precisa ler todos os bytes do disco antes de ficar totalmente residente. Com
banda sustentada \(R\) e sobrecarga \(o\) por camada (seek, init, alocação):

\[
S_\ell=\frac{S}{L},\qquad
u=\frac{S_\ell}{R}+o,\qquad
T_{\text{cold}}=L\,u=\frac{S}{R}+L\,o.
\]

O carregamento progressivo entrega o primeiro token após \(k\) unidades
(embedding + primeira camada, \(k=2\)):

\[
T_{\text{first}}=k\,u,\qquad
G=\frac{T_{\text{cold}}}{T_{\text{first}}}=\frac{L}{k},\qquad
T_{\text{IO,puro}}=\frac{S}{R}\le T_{\text{cold}}.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | tamanho total do modelo | \(7\,516\,192\,768\) (7 GiB) | B |
| \(L\) | número de camadas iguais | \(32\) | camadas |
| \(S_\ell=S/L\) | bytes por camada | \(234\,881\,024\) | B |
| \(R\) | banda fria sustentada do disco | \(500\times10^6\) | B/s |
| \(o\) | sobrecarga por camada | \(0{,}012\) | s |
| \(u=S_\ell/R+o\) | tempo por unidade de carregamento | \(\mathbb{R}_{>0}\) | s |
| \(T_{\text{cold}}\) | tempo de carga fria completa | \(\mathbb{R}_{>0}\) | s |
| \(k\) | unidades antes do primeiro token | \(2\) | camadas |
| \(T_{\text{first}}\) | latência até o primeiro token | \(\mathbb{R}_{>0}\) | s |
| \(G\) | ganho percebido | \(\mathbb{R}_{\ge1}\) | — |

### Hipóteses

- **H1:** o page cache está frio; todos os \(S\) bytes vêm do disco.
- **H2:** a banda \(R=500\) MB/s é sustentada e exclusiva do carregamento.
- **H3:** as 32 camadas são iguais e cada uma paga \(o=12\) ms de sobrecarga.
- **H4:** o carregamento progressivo pode iniciar a inferência com embedding +
  primeira camada enquanto o restante continua em segundo plano, sem reduzir o
  total de bytes transferidos.

### Cena exata e camadas de verificação

\(S_\ell=234\,881\,024\) B; \(S_\ell/R=0{,}469762048\) s;
\(u=0{,}481762048\) s. Carga completa:
\(T_{\text{cold}}=32u=15{,}416385536\) s. I/O puro:
\(S/R=15{,}032385536\) s (a sobrecarga soma \(32\cdot0{,}012=0{,}384\) s).
Primeiro token progressivo: \(T_{\text{first}}=2u=0{,}963524096\) s e
\(G=16\times\). O piso físico \(S/R\) não é violado em nenhuma hipótese.

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, modelo de latência, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy/Z3: decomposição de \(T_{\text{cold}}\), ganho 16× e piso \(S/R\) |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo e dupla via; bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 modelos/bandas/camadas aleatórios e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0037_cold_load.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 3 execuções idênticas e bits fixos vs mpmath |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0037_cold_load.ax` calcula em Axia real o tamanho de camada, o
tempo por unidade, a soma das 32 camadas, o total, o primeiro token e o piso
de I/O, com bits f64 fixados. `src/mecanismo.ax` verifica os mesmos valores no
carregador progressivo: embedding + camada 0 entregam o primeiro token em
0,9635 s (16× antes dos 15,4164 s da carga completa), mas o total e o piso de
banda de 15,0324 s permanecem. O custo honesto é manter o streaming de fundo e
gerenciar buffers parciais; o disco continua sendo o gargalo do total.

### Classificação honesta

`VERIFIED_BROKEN`: a latência até o primeiro token cai 16× com carregamento
progressivo, quebrando a espera pela carga inteira; o tempo total de carga a
frio continua limitado por \(S/R+L o\) e isso é declarado explicitamente.
