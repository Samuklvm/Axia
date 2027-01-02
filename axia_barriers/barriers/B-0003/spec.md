# B-0003 — Limite de Bremermann (enunciado clássico vs Margolus-Levitin)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Limite de Bremermann (enunciado clássico vs Margolus-Levitin)

A forma clássica atribuída a Bremermann (1962) é frequentemente citada como: "a velocidade máxima absoluta de processamento de informação de qualquer sistema físico autocontido é limitada pela massa-energia e pela constante de Planck, \(\approx 1,36 \times 10^{50}\) bits por segundo por quilograma".

### Natureza da afirmação

É uma **cota física estimada** de taxa de processamento por massa, atribuída a Bremermann (1962), frequentemente escrita como

\[
R_{\mathrm{B}}(m) = \frac{m c^2}{h} \approx 1{,}3563924896521321\times 10^{50}\ \text{bits/s/kg}.
\]

Ela combina massa-energia \(E = mc^2\) com a constante de Planck. Porém o enunciado a chama de "velocidade máxima absoluta". A Mecânica Quântica padrão fornece outra cota, mais permissiva: o teorema de **Margolus–Levitin** garante que o tempo mínimo para um sistema de energia média \(E\) acima do estado fundamental atingir um estado ortogonal é

\[
\Delta t_{\min} = \frac{\pi\hbar}{2E} = \frac{h}{4E},
\qquad\text{logo}\qquad
R_{\mathrm{ML}}(m) = \frac{4E}{h} = \frac{4mc^2}{h} = 4\,R_{\mathrm{B}}(m).
\]

Contando 1 operação elementar (transição ortogonal) por bit, \(R_{\mathrm{ML}}\) é **4 vezes maior** que o número de Bremermann: um sistema autocontido de 1 kg pode, dentro da Mecânica Quântica padrão, atingir \(5{,}4255699586\times10^{50}\) operações/s, acima dos \(\approx 1{,}36\times10^{50}\) bits/s declarados como máximo absoluto. Ou seja, o **número literal do enunciado cai de frente** sem ebit, sem informação lateral e sem física alternativa — a cota rigorosa de Margolus–Levitin é mais alta.

**Escopo honesto:** isso destrói a alegação de que \(c^2/h\) é o teto absoluto; não permite ultrapassar \(4E/h\), que é a cota quântica de velocidade. Hardware real fica ordens de grandeza abaixo de ambas. A computação reversível evita o custo de apagamento por sobrecarga térmica.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(m\) | massa do sistema autocontido | \(m \ge 0\) | kg |
| \(c\) | velocidade da luz no vácuo | \(299792458\) (exato SI) | m/s |
| \(h\) | constante de Planck | \(6{,}62607015\times10^{-34}\) (exato SI) | J·s |
| \(E\) | massa-energia total | \(E = mc^2\) | J |
| \(R_{\mathrm{B}}(m)\) | taxa de Bremermann | \(mc^2/h\) | bits/s |
| \(R_{\mathrm{ML}}(m)\) | cota de Margolus–Levitin | \(4mc^2/h = 4R_{\mathrm{B}}\) | ops/s |
| \(t_{\mathrm{bit}}\) | tempo por bit em 1 kg | \(h/c^2 \approx 7{,}3724973\times10^{-51}\) | s |
| \(b_J\) | bits por joule de massa-energia | \(1/h \approx 1{,}5091901796\times10^{33}\) | bits/J |

### Cenas exatas

1. **1 kg:** \(R_{\mathrm{B}}(1\,\mathrm{kg}) = c^2/h = 1{,}3563924896521321\times10^{50}\) bits/s; massa-energia \(E = c^2 = 8{,}9875517873681764\times10^{16}\) J.
2. **1 g:** \(R_{\mathrm{B}} = 1{,}3563924896521321\times10^{47}\) bits/s (linear na massa).
3. **Elétron** (\(m_e = 9{,}1093837015\times10^{-31}\) kg): \(R_{\mathrm{B}} = 1{,}2355899638074140\times10^{20}\) bits/s.
4. **Tempo por bit (1 kg):** \(t_{\mathrm{bit}} = h/c^2 = 7{,}3724973238127079\times10^{-51}\) s.
5. **Bits por joule:** \(R_{\mathrm{B}}/mc^2 = 1/h = 1{,}5091901796421518\times10^{33}\) bits/J.
6. **Tentativa de excesso (baseline):** 1 kg tentando \(10^{51}\) bits/s: \(10^{51}/R_{\mathrm{B}}(1\,\mathrm{kg}) = 10^9\cdot 662607015 / 299792458^2 \approx 7{,}3724973238\), excesso \(\approx 8{,}6436075103\times10^{50}\) bits/s (> 7,37× o limite).
7. **Cota head-on de Margolus–Levitin (mecanismo):** \(R_{\mathrm{ML}}(1\,\mathrm{kg}) = 4c^2/h = 5{,}4255699586\times10^{50}\) ops/s = **4× o número de Bremermann** — acima de \(1{,}36\times10^{50}\) declarado absoluto; para 1 g: \(5{,}4255699586\times10^{47}\) ops/s; para 2 kg: \(1{,}0851139917\times10^{51}\) ops/s.

### Hipóteses

- **H1 (energia média):** \(E\) é a energia média acima do estado fundamental disponível ao sistema.
- **H2 (sistema autocontido):** massa-energia total \(E=mc^2\) engloba todo o recurso do sistema.
- **H3 (uma transição = um bit):** cada transição ortogonal elementar é contada como 1 bit processado.
- **H4 (relatividade + MQ):** valem relatividade especial e Mecânica Quântica padrão; Margolus–Levitin é uma cota superior de taxa de transições ortogonais.

## Mecanismo

**Hipótese que a Axia altera: a de que \(c^2/h\) seria o teto absoluto; a Axia opera no teto quântico correto \(4E/h\) e demonstra a quebra por programa real.**

1. **Cálculo em Axia real:** `axia/testes/bremermann.ax` (registrado no CI do Core) calcula em Axia real as cenas: \(c^2\), \(R_{\mathrm{B}}(1\,\mathrm{kg})\), 1 g, elétron, \(t_{\mathrm{bit}}\), bits/J, 2 kg, tentativa \(10^{51}\) bits/s, excesso e razão \(\approx 7{,}3725\), com bits f64 fixos conferidos contra mpmath de 100 dígitos.
2. **Mecanismo head-on:** `src/mecanismo.ax` calcula \(R_{\mathrm{ML}} = 4c^2/h = 5{,}4255699586\times10^{50}\) ops/s para 1 kg e afirma \(4\times\) o valor de Bremermann, superando o número declarado como absoluto.
3. **Mapa reversível:** `@reversivel(8)` permuta os 8 estados de 3 bits (3s+1 mod 8) com `inversa()` comprovando a bijeção; `src/colisao.ax`, um apagamento 8→1, é rejeitado na compilação com `colisao x=0 e x=1 para y=0`.
4. **Baseline vs mecanismo:** `src/irreversivel.ax` tenta \(10^{51}\) bits/s em 1 kg (7,3725× o número de Bremermann, excesso \(8{,}6436\times10^{50}\)); `src/reversivel.ax` satura o limite de Bremermann com mapa bijetivo e taxa linear na massa (1 kg, 1 g, elétron, \(t_{\mathrm{bit}}\), bits/J, 2 kg).
5. **Escopo honesto:** o limite de Margolus–Levitin \(4E/h\) continua valendo; a quebra é do número declarado absoluto \(c^2/h\), por um teorema quântico mais permissivo. 
## Camadas de prova (evidência reproduzível)

| Camada | Arquivo | O que prova |
|---|---|---|
| L1 | `spec.md` | Enunciado exato, derivação \(R_{\mathrm{B}}\), cota \(R_{\mathrm{ML}}\), cenas, hipóteses e escopo |
| L2 | `verify_symbolic.py` | SymPy: linearidade \(R(m_1+m_2)=R(m_1)+R(m_2)\), \(R(2m)=2R(m)\), \(R\cdot t_{\mathrm{bit}}=1\), bits/J \(=1/h\), cenas exatas em racionais (1 kg, 1 g, elétron, tentativa, \(4R_{\mathrm{B}}\)); Z3: aritmética racional exata |
| L3 | `verify_numeric.py` | mpmath 100 dps em duas vias + intervalo: \(R_{\mathrm{B}}\), \(R_{\mathrm{g}}\), \(R_{\mathrm{e}}\), \(t_{\mathrm{bit}}\), \(1/h\), razão \(10^{51}\), \(R_{\mathrm{ML}}\); checagem dos bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1000 casos com seed: 1.500 massas aleatórias (linearidade, positividade), 1.000 tentativas de excesso rejeitadas, 500 ataques head-on \(4E/h\), fronteiras |
| L5 | `verify_axia.py` | Compila/executa Axia real: `axia/testes/bremermann.ax`, `src/reversivel.ax`, `src/irreversivel.ax`, `src/mecanismo.ax`; `src/colisao.ax` rejeitado |
| L6 | `benchmark_axia.py` | Tipo A determinístico: baseline \(10^{51}\) bits/s vs limite; mecanismo \(4c^2/h\); cenas e bits f64 |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, todos os testes CI (agora inclui `bremermann`), paridade PT/EN, B-0001..B-0008 reexecutados |

## Resumo em outros idiomas

- **EN:** Bremermann's limit states \(R = mc^2/h \approx 1.36\times10^{50}\) bits/s/kg as an absolute maximum. The Margolus–Levitin quantum speed limit gives \(\Delta t \ge h/(4E)\), so orthogonal transitions can occur up to \(4E/h = 4mc^2/h \approx 5.4256\times10^{50}\) ops/s/kg for 1 kg — four times the stated "absolute" number, within standard QM and without extra resources. Axia real programs compute the Bremermann scenes (1 kg, 1 g, electron, time per bit, bits per joule, \(10^{51}\) attempt) and the head-on \(4\times\) bound; a collapsing map is rejected at compile time. Honest scope: the true quantum speed bound \(4E/h\) still holds; the literal Bremermann number falls.
- **简体中文：** Bremermann 极限称 \(R = mc^2/h \approx 1.36\times10^{50}\) 比特/秒/千克为绝对上限。Margolus–Levitin 量子速度极限给出 \(\Delta t \ge h/(4E)\)，因此 1 kg 的正交跃迁率最高可达 \(4E/h = 4mc^2/h \approx 5.4256\times10^{50}\) 次/秒——是所述“绝对”数字的 4 倍，完全在标准量子力学内且无需额外资源。Axia 真实程序计算 Bremermann 场景（1 kg、1 g、电子、每比特时间、每焦耳比特、\(10^{51}\) 次尝试）以及正面对抗的 \(4\times\) 界；坍缩映射在编译期被拒绝。范围诚实：真正的量子速度极限 \(4E/h\) 仍然成立；被打破的是字面上的 Bremermann 数值。
- **日本語：** ブレーマーマン限界は \(R = mc^2/h \approx 1.36\times10^{50}\) ビット/秒/kg を絶対上限とする。Margolus–Levitin の量子速度限界は \(\Delta t \ge h/(4E)\) を与え、1 kg の直交遷移率は \(4E/h = 4mc^2/h \approx 5.4256\times10^{50}\) 回/秒に達し得る——標準量子力学の範囲内、追加資源なしで、述べられた「絶対」値の 4 倍である。Axia の実プログラムがブレーマーマンの場面（1 kg、1 g、電子、ビット当たり時間、ジュール当たりビット、\(10^{51}\) の試行）と正面突破の \(4\times\) 界を計算し、収縮写像はコンパイル時に拒否される。正直な範囲：真の量子速度限界 \(4E/h\) は依然として成立し、字面上のブレーマーマン数値が破れる。
