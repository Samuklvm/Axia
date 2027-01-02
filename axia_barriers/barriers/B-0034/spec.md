# B-0034 — Amplificação de Leitura de Setor 4 KiB em Acessos Esparsos a Pesos Out-of-Core

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Amplificação de Leitura de Setor 4 KiB em Acessos Esparsos a Pesos Out-of-Core

### Natureza da afirmação

O disco lê no mínimo um setor de \(S=4096\) B. Quando pesos quantizados de
\(b=2\) B são acessados em posições distantes, cada acesso paga \(S\) bytes de
I/O para entregar \(b\) bytes úteis. Para \(N\) acessos esparsos em setores
distintos e payload total \(U=Nb\):

\[
B_{\text{lidos}}=N S,\qquad
A=\frac{B_{\text{lidos}}}{U}=\frac{S}{b}=2048,\qquad
\text{ganho}=\frac{A_{\text{esparso}}}{A_{\text{empacotado}}}.
\]

Se os mesmos \(N\) pesos forem empacotados contiguamente em um bloco alinhado
(SoA/blocagem), o número de setores distintos é
\(\lceil U/S\rceil\), de modo que \(B_{\text{lidos}}=\lceil U/S\rceil S\) e
\(A_{\text{empacotado}}=\lceil U/S\rceil S/U\ge1\), com igualdade quando \(U\) é
múltiplo de \(S\).

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(S\) | tamanho do setor | \(4096\) | B |
| \(b\) | bytes por peso quantizado | \(2\) | B |
| \(N\) | número de pesos acessados | \(4096\) (teste), \(2048\) (mecanismo) | pesos |
| \(U=Nb\) | payload útil | \(8192\) (teste), \(4096\) (mecanismo) | B |
| \(\text{off}_i\) | deslocamento do i-ésimo acesso | \(\mathbb{N}\) | B |
| \(\sigma(\text{off})\) | setor \(\lfloor\text{off}/S\rfloor\) | \(\mathbb{N}\) | — |
| \(B_{\text{lidos}}\) | bytes de disco lidos | \(\mathbb{N}\) | B |
| \(A\) | amplificação \(B_{\text{lidos}}/U\) | \(\mathbb{R}_{\ge1}\) | — |

### Hipóteses

- **H1:** a unidade mínima de leitura é um setor de \(S=4096\) B; não há
  read-ahead, compressão de disco nem cache de setores entre acessos.
- **H2:** cada peso ocupa \(b=2\) B e todos os acessos têm o mesmo tamanho.
- **H3:** no layout esparso, o i-ésimo peso está no início do setor \(i\), isto é,
  \(\text{off}_i=iS\), portanto todos os \(N\) setores são distintos.
- **H4:** o layout empacotado reordena os pesos em memória secundária, preservando
  os valores e o conjunto de acessos (mudança de representação SoA/blocada).

### Cena exata e camadas de verificação

No teste, \(N=4096\), \(U=8192\) B. O layout esparso toca 4096 setores e lê
\(16\,777\,216\) B (16 MiB), amplificação \(2048\times\). O empacotado ocupa 2
setores contíguos, lê \(8192\) B e tem amplificação \(1\times\): redução de
\(2048\times\) no tráfego. No mecanismo, \(N=2048\) pesos de 2 B (4096 B úteis)
cabem em 1 setor; o esparso leria \(8\,388\,608\) B (8 MiB) contra \(4096\) B,
redução de \(2048\times\) e amplificação de \(2048\times\) para \(1\times\).

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, lei de amplificação, hipóteses e unidades |
| L2 | `verify_symbolic.py` | SymPy/Z3: \(A=S/b\), contagem de setores, cotas e cena |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo e dupla via; bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 conjuntos esparsos/compactos aleatórios e fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0034_sector_amp.ax` e `src/mecanismo.ax` |
| L6 | `benchmark_axia.py` | Tipo A: 3 execuções idênticas e bits fixos vs mpmath |
| L7 | `verify_regression.py` | Regressão global e auditoria independente |

## Mecanismo

`axia/testes/b0034_sector_amp.ax` constrói em Axia as listas reais de
deslocamentos dos dois layouts (4096 posições cada), conta setores distintos
pela divisão inteira por 4096 e fixa os bits f64 da amplificação e dos bytes.
`src/mecanismo.ax` empacota 2048 pesos em um único setor: verifica que o acesso
esparso atravessaria 2048 setores (8 MiB) enquanto o bloco compacto usa 1 setor
(4 KiB), com amplificação \(1\times\) e ganho de \(2048\times\). O custo honesto
é a reescrita/transposição única do arquivo de pesos para a ordem de acesso; se
o padrão de acesso mudar por completo, o bloco precisa ser preparado de novo.

### Classificação honesta

`VERIFIED_BROKEN`: a amplificação de setor é quebrada de frente mudando a
representação para pesos empacotados/SoA (2048× menos bytes no caso exato), sem
negar que acessos verdadeiramente aleatórios a setores distintos continuam
pagando o setor inteiro de 4 KiB.
