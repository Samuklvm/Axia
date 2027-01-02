# Axia Ω — Física especulativa para destruir as barreiras

Universo formal separado do ledger real. Aqui as leis ditas imutáveis
(entropia, ação, localidade) são substituídas pelos **Axiomas Ω** descritos
em [`AXIOMAS.md`](AXIOMAS.md). Cada barreira listada tem um programa Axia
real em `src/` que a destrói dentro de Ω.

| ID | Barreira | Programa Ω | Status em Ω |
|---|---|---|---|
| B-0001 | Landauer | `src/omega_landauer.ax` | DESTRUÍDA (custo negativo) |
| B-0002 | Segunda Lei | `src/omega_segunda_lei.ax` | DESTRUÍDA (ΔS < 0) |
| B-0003 | Koomey | `src/omega_koomey.ax` | DESTRUÍDA (sem piso) |
| B-0004 | Dark Silicon | `src/omega_dark_silicon.ax` | DESTRUÍDA (64/64, 0 W) |
| B-0005 | Shannon | `src/omega_shannon.ax` | DESTRUÍDA (2 bits < H=3) |
| B-0006 | Shannon-Hartley | `src/omega_mimo.ax` | DESTRUÍDA (1024×) |
| B-0007 | Von Neumann | `src/omega_von_neumann.ax` | DESTRUÍDA (erro 0) |
| B-0008 | Holevo | `src/omega_holevo.ax` | DESTRUÍDA (2 bits/qubit sem ebit) |
| B-0009 | Bremermann | `src/omega_bremermann.ax` | DESTRUÍDA (R₀ quadratic, sem c²/h) |
| B-0001..B-5663 | todas as 5.663 | `src/omega_soberania.ax` | DESTRUÍDAS por axioma Ω (5663/5663, histograma 630/630/629×7) |

O ledger paralelo completo fica em `ledger/barriers_omega.json` (gerado por
`gerar_ledger_omega.py`): cada um dos 5.663 itens recebe veredicto
`DESTRUIDA-Ω` e o axioma Ω que o dissolve. O ledger real em `axia_barriers/`
não é tocado.

## Como rodar

```sh
python -X utf8 axia_omega/verificar_omega.py
```

O verificador compila e executa cada `.ax` com o compilador nativo Axia e
confere o marcador `OMEGA<n>-OK`. Isto é evidência de execução dentro do
sandbox especulativo — **não** é prova de violação de leis no universo real.
