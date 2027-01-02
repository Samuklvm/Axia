# B-0067 — Overhead de Validação de Shaders e Cópias de Buffer em WebGPU / WebGL

## L1 — Formalização exata

**Enunciado oficial (transcrição exata do ledger):**

> Overhead de Validação de Shaders e Cópias de Buffer em WebGPU / WebGL

### Natureza da afirmação

Cada draw pode disparar validação completa do pipeline de shader (64 unidades de
shader + 24 de bind group = 88 unidades) e copiar 4.096 B de estado de buffer. O
mecanismo Axia usa cache de pipelines por variante de shader e upload empacotado
de 64 B por draw. Para 512 draws e 8 variantes, as validações caem de 45.056 para
1.216 unidades e as cópias de 2.097.152 B para 32.768 B.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(D\) | draws por quadro | \(\{512\}\) | draw |
| \(V\) | variantes de shader | \(\{8\}\) | pipeline |
| \(c_s,c_b\) | custo de validação de shader/bind | \(\{64\},\{24\}\) | unidade |
| \(c_{\mathrm{val}}\) | validação por pipeline novo | \(\{88\}\) | unidade/pipeline |
| \(S_{\mathrm{draw}}\) | estado copiado por draw no baseline | \(\{4096\}\) | B/draw |
| \(S_{\mathrm{up}}\) | uniforme empacotado por draw | \(\{64\}\) | B/draw |
| \(c_{\mathrm{lookup}}\) | consulta ao cache por draw | \(\{1\}\) | unidade/draw |
| \(\kappa\) | preço do modelo de custo | \(1\text{ unidade}/64\text{ B}\) | — |

### Equações

A variante do draw \(i\) é \(v(i)=(5i+3)\bmod 8\). Como \(\gcd(5,8)=1\), \(v(i)\)
percorre as 8 variantes como uma permutação periódica; em 512 draws cada
variante aparece 64 vezes. Logo há \(V=8\) pipelines únicos e
\(D-V=504\) acertos de cache.

Baseline:
\[
U_{\mathrm{val}}^{\mathrm{base}}=D(c_s+c_b)=512\cdot88=45\,056,
\qquad
B_{\mathrm{copy}}^{\mathrm{base}}=D\cdot4096=2\,097\,152\ \text{B},
\]
\[
C_{\mathrm{base}}=U_{\mathrm{val}}^{\mathrm{base}}+\kappa B_{\mathrm{copy}}^{\mathrm{base}}
=45\,056+\frac{2\,097\,152}{64}=77\,824.
\]

Axia:
\[
U_{\mathrm{val}}^{\mathrm{Axia}}=V(c_s+c_b)+D\,c_{\mathrm{lookup}}
=8\cdot88+512=1\,216,
\]
\[
B_{\mathrm{copy}}^{\mathrm{Axia}}=D\cdot64=32\,768\ \text{B},
\qquad
C_{\mathrm{Axia}}=1\,216+\frac{32\,768}{64}=1\,728.
\]

Razões:
\[
\frac{U_{\mathrm{val}}^{\mathrm{base}}}{U_{\mathrm{val}}^{\mathrm{Axia}}}
=\frac{45\,056}{1\,216}=\frac{704}{19}\approx37{,}0526,
\qquad
\frac{B_{\mathrm{copy}}^{\mathrm{base}}}{B_{\mathrm{copy}}^{\mathrm{Axia}}}=64,
\]
\[
\frac{C_{\mathrm{base}}}{C_{\mathrm{Axia}}}
=\frac{77\,824}{1\,728}=\frac{1\,216}{27}\approx45{,}0370.
\]

### Hipóteses

- **H1:** cada pipeline novo custa \(64+24=88\) unidades de validação.
- **H2:** o shader é identificado por sua variante \(v(i)\); pipelines já vistos
  são reutilizados do cache com custo de consulta 1 unidade por draw.
- **H3:** o baseline copia 4.096 B de estado por draw; o mecanismo empacota 64 B
  de uniformes por draw.
- **H4:** o modelo de custo total converte cópias a 1 unidade por 64 B e soma as
  validações.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Fórmulas de validação, cache, cópias e custo |
| L2 | `verify_symbolic.py` | SymPy: custos/razões exatas; Z3: identidades \(45056/1216=704/19\) e \(77824/1728=1216/27\) |
| L3 | `verify_numeric.py` | mpmath 100 dps, intervalo, dupla via e bits f64 fixos |
| L4 | `verify_adversarial.py` | 1.200 casos aleatórios de draws/variantes e fronteiras de cache |
| L5 | `verify_axia.py` | `axia/testes/b0067_webgpu.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico com 3 execuções e bits contra mpmath |
| L7 | `verify_regression.py` | Regressão global e ledger |

## Mecanismo

O teste `axia/testes/b0067_webgpu.ax` gera a sequência de variantes, conta
acertos de cache, validações e cópias de estado e fixa os bits das oito
grandezas. Saída fixa:

```
BITS 4676425263070838784 4653062840003854336 4630411511614875756 4701758010974797824 4634204016564240384 4631535216785057868 4680084437768077312 4655314639817539584
WEBGPU 512 8 504 8 704 512 32768
AXIA-OK
```

O mecanismo `src/mecanismo.ax` repete o modelo para 128 draws e 4 variantes
\((3i+1)\bmod4\): 124 acertos, 480 unidades de validação, 8.192 B de cópias,
custo baseline 19.456, custo Axia 608 e razão \(32\times\), terminando com
`MECANISMO 124 480 8192 4629700416936869888` e `B0067-MECANISMO-OK`.

### Classificação honesta

`VERIFIED_BROKEN`: o overhead de validação e cópia é quebrado para esta carga ao
reutilizar pipelines já validados (cache por variante) e empacotar uploads de
uniformes. A classificação é específica ao modelo de custo e à carga de 8
variantes; não afirma que validação de shader seja gratuita nem que qualquer
sequência sem reuso tenha o mesmo ganho.