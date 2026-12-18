> **⚠️ Aviso de redirecionamento (2026-12-18):** este documento foi **substituído como referência canônica** pelo [`00_documento_mestre_axia.md`](00_documento_mestre_axia.md) (Documento Mestre da Axia, v1.0 consolidado — 4 Horizontes H1–H4, 6 Leis do Cálculo $\Delta\Phi$, pilha Camada $-4\to+6$, gramática bilíngue, ecossistema Axia-Net/Coletivo/Portal/ZK-Mesh/Imunologia/Landauer/`@qpu`/`@fotonico` e tabela mestra de resultados `EXP-001` → `EXP-002 run_06/002b/002c`). O conteúdo abaixo é preservado integralmente como **registro histórico v0.1** (não normativo); em caso de divergência, prevalece o documento mestre.

---

# Visão Geral da Linguagem Axia (`.ax`) e do Cálculo Formal $\Delta\Phi$ *(rascunho histórico v0.1 — preservado)*

> **Status:** Rascunho Arquitetural v0.1 — *A sintaxe, o sistema de tipos e o compilador da Axia só serão congelados após validação empírica dos operadores matemáticos fundamentais na série `EXP-001+`.*

---

## 1. Motivação

Linguagens generalistas atuais (Python, C++, Rust) e compiladores de tensores (XLA, Triton, TorchInductor) partem da premissa de que a unidade fundamental de computação em IA é um **array denso de números reais em ponto flutuante** submetido a operações lineares euclidianas.

A linguagem **Axia** (extensão de arquivo `.ax`) é projetada para expressar nativamente o **Cálculo $\Delta\Phi$**, onde a semântica matemática da arquitetura de IA coincide diretamente com a execução física eficiente em memória e silício.

---

## 2. Os 5 Fundamentos do Cálculo $\Delta\Phi$

### Fundamento 1 — Computação Orientada a Deltas ($\Delta x = 0 \implies \text{custo zero}$)
- O estado de um programa Axia evolui por diferenciais explícitos $\Delta x$ em vez de recomputações totais por frame/token.
- Se uma variável ou subárvore de estado satisfaz $\|\Delta x\| \le \epsilon$, o runtime e o código gerado garantem omissão estrutural de atualização (*zero-cost quiescence*).
- No sistema de tipos, valores podem carregar prova estática ou máscara dinâmica de suporte ativo (*dirty mask*).

### Fundamento 2 — Geometria Não-Euclidiana de Primeira Classe ($\mathbb{H}^n$ e $\mathcal{C}\ell_{p,q}$)
- Variedades geométricas são **tipos nativos**, não meros vetores `float32[d]` sem semântica:
  - `PoincareBall<d, c>` ($\mathbb{B}_c^d$) com invariante de domínio garantido ($\sqrt{c}\|x\|_2 < 1$) e operadores intrínsecos ($\log_0^c$, $\exp_0^c$, $d_c$).
  - `Clifford<p, q>` para transformações rotacionais, reflexões e simetrias equivariantes.
- O verificador de tipos impede misturar indevidamente vetores do espaço tangente $T_0\mathbb{B}_c^d$ com pontos da variedade $\mathbb{B}_c^d$ sem projeção explícita.

### Fundamento 3 — Aritmética Tropical-Ternária ($\mathbb{T}_3$)
- Suporte nativo ao tipo escalar `trit` ($\{-1, 0, +1\}$) e tensores empacotados `TritMat<m, d>` (empacotamento compacto de múltiplos trits por byte, sem expandir para FP32 na inferência).
- Semianéis algébricos parametrizáveis no sistema de tipos:
  - Álgebra clássica $(+, \times)$
  - Álgebra aditiva ternária $(+, \pm)$ com zero multiplicações
  - Álgebra tropical-ternária bipolar $(\max, +, -)$ com zero multiplicações e fluxo de gradiente monotônico durante treinamento.
- Garantia verificável em tempo de compilação (`@no_mul`) de que um kernel de inferência emite **zero instruções de multiplicação matricial**.

### Fundamento 4 — Dinâmica de Atratores e Profundidade Adaptativa
- Em vez de pilhas rígidas de $N$ camadas idênticas, o Cálculo $\Delta\Phi$ oferece o primitivo de ponto fixo $\Phi^*(x) = \lim_{t \to T^*} \Phi^{(t)}(x)$ com critério de parada baseado em contração métrica $d_c(x_{t+1}, x_t) < \delta$ e orçamento máximo de passos $T_{\max}$.
- Entradas simples convergem em poucos passos; entradas ambíguas ou hierarquicamente profundas consomem mais iterações automaticamente.

### Fundamento 5 — Complexidade Progressiva
- **Camada 0 (Expressiva — Humanos e IAs):** sintaxe declarativa limpa, inferência de curvatura/tipos e composição direta de operadores geométricos.
- **Camada 1 (Estrutural):** controle explícito de quantização, empacotamento de trits, limiares de delta e restrições `@no_mul`.
- **Camada 2 (Cirúrgica / Hardware):** controle explícito de layout em cache, registradores SIMD/bitwise e alocação estática sem coletor de lixo.

---

## 2.1 Primitiva #1 Validada — `Hyp-T3-Shift` (Bit-Shift Diádico Hiperbólico)

A primeira primitiva empírica do Cálculo $\Delta\Phi$ foi validada no `EXP-001 run_02`:

- **Definição operacional:** pesos ternários $\widehat{W}\in\{-1,0,+1\}^{m\times d}$ com STE monotônico sem zona morta; escala diádica aprendível por neurônio de saída $k_i=\operatorname{clip}(\operatorname{round}(s_i),-12,4)$ aplicada via bit-shift $2^{k_i}$ (`ldexp`), resultando em $u_i = 2^{k_i}(\sum_{j\in S_i^+} v_j - \sum_{j\in S_i^-} v_j) + b_i$ e projeção $y=\exp_0^c(u)$.
- **Veredito:** `Hyp-T3-Shift` em $d=32$ atingiu mAP `0.8864` (vs. `0.8654` de `Euc-FP32 d=64`) usando **`2,88%` dos bits efetivos** e **`MUL = 0` exato**, com exatamente $m$ shifts por camada. Em $d=16$ superou o `Hyp-T3-Lin` anterior (mAP `0.7984` vs. `0.5393`).
- **Regra geométrica descoberta (invariante de implementação):** **nunca aplicar RMS/LayerNorm que destrua a norma radial no espaço tangente hiperbólico**. A ablação `Hyp-T3-Shift-RMS` (normalização RMS por potência de 2 antes de $\exp_0^c$) colapsou para mAP $\le 0.116$, pois a distorção geodésica exige amplitude radial escalar; normalizar a norma apaga a codificação de distância. Da mesma forma, o candidato de invariante conformal $\tilde{r}^*=\sqrt{c^*}\,r_{\text{med}}$ permanece estável para `Hyp-FP32` ($\approx 0.95\text{–}0.97$, CV `2,5–7,2%`), reforçando que a norma radial deve ser preservada, não normalizada.

---

## 2.2 Visão Expandida do Ecossistema Axia

### Núcleo matemático mínimo com pontes FFI nativas
O núcleo da Axia permanece pequeno e auditável: tipos para geometria não-euclidiana (`PoincareBall<d,c>`, `Clifford<p,q>`), aritmética tropical-ternária (`trit`, `TritMat`, `@no_mul`), deltas explícitos e o primitivo de ponto fixo $\Phi^*$. A integração com o mundo externo se dá por **pontes FFI de custo zero** sobre uma ABI estável comum:
- **C/Rust ABI custo-zero:** structs `#[repr(C)]` e funções sem alocação/GC no caminho crítico, permitindo embutir kernels Axia diretamente em bibliotecas C/Rust e sistemas operacionais.
- **Python nativo:** módulo de extensão/`ctypes`/buffer protocol compartilhando os mesmos ponteiros de tensor empacotado, sem cópia no caminho de inferência.
- **WASM/JS:** compilação do núcleo para WebAssembly linear-memory com bindings JS finos, viabilizando execução no navegador e na borda com o mesmo layout de trits e deltas.

### Dialeto declarativo incremental de UI/Estilo sobre DBSP
Sobre o núcleo, a Axia expõe um **dialeto declarativo incremental de UI e Estilo** que trata a interface como um fluxo de estados e deltas, não como uma árvore reconstruída a cada frame:
- **Modelo de execução:** consultas diferenciais sobre fluxos de deltas segundo **DBSP** (*Database Stream Processor*): cada widget/regra de estilo é uma visão incremental que reage apenas a $\Delta x \ne 0$; quando $\Delta x = 0$, a atualização é estruturalmente omitida (custo zero, alinhado ao Fundamento 1).
- **Alvos de compilação:** o mesmo grafo incremental compila para **GPU nativa** (kernels de layout/estilo em paralelo) ou para **HTML/CSS/WASM** (diffs mínimos de DOM e regras de estilo incrementais), preservando semântica idêntica entre alvos.

---

## 3. Esboço Ilustrativo (Não-Normativo) de um Operador `.ax`

```axia
// Esboço conceitual sujeito a validação pós EXP-001+
manifold H16 = PoincareBall<dim=16, c=0.5>;

@no_mul
operator T3TropicalLayer(
    x: H16,
    W: TritMat<16, 16>,
    theta: Tangent<H16>,
    b: Tangent<H16>
) -> H16 {
    let v = log0(x);
    let u = relu(trop_max_pos(W, v + theta))
          - relu(trop_max_neg(W, v + theta))
          + b;
    return exp0(u);
}
```

---

## 4. Critério de Evolução para Especificação Formal

A passagem deste rascunho para a gramática formal (`01_calculo_delta_phi.md`) depende diretamente dos vereditos experimentais:
- `EXP-001` valida (ou refuta/ajusta) o Fundamento 2 + Fundamento 3 ($\mathbb{T}_3\text{-}\mathbb{H}^n$ e $\mathbb{T}_3\text{-Lin-}\mathbb{H}^n$).
- Experimentos futuros (`EXP-002+`) validarão propagação por deltas ($\Delta x = 0$), atratores de ponto fixo e operadores de Clifford.
