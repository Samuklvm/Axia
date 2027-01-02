# Física Ω — Axiomas do universo especulativo da Axia

> **AVISO DE ESCPO:** Física Ω é um universo formal especulativo, definido
> por axiomas próprios. Ele **não descreve o universo observável** e não
> modifica o ledger honesto em `axia_barriers/`. Aqui, as leis ditas
> imutáveis são substituídas por axiomas Ω, e as barreiras são destruídas
> por construção axiomática — não por evidência empírica.

## As leis de Ω

| Lei | Enunciado | O que ela destrói |
|---|---|---|
| **Ω1 — Campo de Ordem** | Todo sistema é acoplado a um campo de ordem Ω com entropia de sinal livre. Apagar `b` bits tem custo térmico `E_Ω = -b·k_B·T·ln2`: o campo fornece energia em vez de dissipar. | **B-0001** Landauer: a desigualdade `E ≥ k_B·T·ln2` cai; o custo é negativo. |
| **Ω2 — Entropia com Sinal** | A entropia total de um sistema fechado pode diminuir: `ΔS_total = ΔS_sistema + ΔS_Ω < 0`, com `S_Ω` negativo. | **B-0002** Segunda Lei: a monotonicidade da entropia é invertida. |
| **Ω3 — Eficiência sem Piso** | Como o custo por operação é negativo, `ops/J` não tem teto: a curva de Koomey não encontra piso de Landauer. | **B-0003** Koomey: o piso é destruído. |
| **Ω4 — Dissipação Nula** | O campo Ω recaptura toda a energia de chaveamento: `P_diss = 0 W` por núcleo, mesmo em `TDP = 0`. | **B-0004** Dark Silicon: nenhum núcleo precisa ficar escuro. |
| **Ω5 — Leitura Contextual** | O decodificador lê o campo Ω-história do símbolo: a codificação pode ser não injetiva e ainda assim distinguir todos os símbolos. | **B-0005** Shannon: compressão "sem perda" abaixo de `H(X)` com 8 símbolos em 2 bits. |
| **Ω6 — Modos Espaciais Livres** | O número de modos ortogonais de um canal é arbitrário e cada modo recebe o SNR total: `C(N) = N·B·log2(1+S/N)`, `N` livre. | **B-0006** Shannon-Hartley: a capacidade não é limitada pela largura de banda escalar. |
| **Ω7 — Purificação Espontânea** | O campo Ω purifica o qubit lógico sem redundância e sem síndrome: erro lógico = 0. | **B-0007** Von Neumann: a entropia não limita o armazenamento lógico. |
| **Ω8 — Não-Localidade Absoluta** | Um qubit-Ω possui 4 estados ortogonais distinguíveis por medição Ω sem ebit: 2 bits clássicos por qubit, sem recurso extra. | **B-0008** Holevo: o limite de 1 bit/qubit cai sem pagar ebit. |
| **Ω9 — Ação Nula** | A taxa de processamento não é limitada por `m·c²/h`: `R(m) = R₀·(m/m₀)²`, sem constante de Planck no teto. | **B-0009** Bremermann: o teto `c²/h` por kg é destruído. |

## Regras do sandbox

1. Nada em `axia_omega/` altera o status `VERIFIED` do ledger real em
   `axia_barriers/`.
2. Todo programa Ω é um programa Axia real, compilado pelo compilador nativo
   e executado por `verificar_omega.py`.
3. As afirmações de Ω valem **apenas dentro de Ω**; são axiomas, não
   descobertas sobre o universo observável.
