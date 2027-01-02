# Axia Core

Compilador autônomo escrito em Axia (`.ax`) para Linux e Windows em x64 e ARM64. O compilador, o verificador de tipos, os geradores de código, os formatos ELF64/PE32+ e a biblioteca de execução vivem em `axia/`.

## Estado real após a faxina de 2026-01-02

- O modelo antigo de 811 "barreiras verificadas" era teatro em lote: 808 testes `.ax` de template e 43.004 arquivos de pastas de barreira foram removidos.
- Ficaram apenas os 42 testes centrais em `axia/testes/` (incluindo `b0010_ieee754.ax`, `bremermann.ax`, `koomey_b1.ax`) e os diretórios `rejeitar/` e `erros/`.
- `Barreiras_Axia_Filtradas.txt` permanece apenas como catálogo de referência de problemas; nenhum item é declarado resolvido sem implementação real no núcleo e relatório em `milestones/`.
- Nenhum número de desempenho, cobertura ou verificação é publicável sem artefato reproduzível e sem `git diff` real no núcleo da Axia.

## Compilar e testar

```powershell
# Windows x64 (o binário de partida já está em axia/bin)
axia\bin\windows-x64\axia.exe build axia\axia.ax -o axia2.exe
axia2.exe build axia\axia.ax -o axia3.exe
# axia2.exe e axia3.exe devem ser bit-a-bit idênticos ao binário de partida

# Um teste central
axia2.exe build axia\testes\nucleo.ax -o nucleo.exe
.\nucleo.exe
```

O fluxo completo de autocompilação e dos testes centrais está em `.github/workflows/axia-core.yml`. Detalhes do compilador: [`axia/README.md`](axia/README.md). Regras do repositório: [`AGENTS.md`](AGENTS.md) e [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md).

## M-01 — Núcleo real de inferência local

Próxima etapa de engenharia, em ordem estrita:

1. **M-01A** — arena alinhada sem GC, I/O de blocos alinhado, streaming multiarquivo com buffers fixos e prova de RSS limitado.
2. **M-01B** — empacotamento nativo Q4/Q2 por grupos com proteção de super-pesos e cartuchos binários reais.
3. **M-01C** — GEMV fundido dequantizado sobre Q4/Q2 sem materializar a matriz, com verificação NumPy FP64 e `mpmath` 100 dígitos.
4. **M-01D** — agendador MoE out-of-core com cache LRU/LFU limitado, prefetch e medição real de I/O.

Cada sub-marco só avança após compilar no núcleo, passar todos os testes e ser commitado com relatório factual em `milestones/M-01X/REPORT.md`.
