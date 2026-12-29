# Protocolo de Experimentos — Laboratório Axia

Cada experimento vive em sua própria pasta numerada (`EXP-XXX-nome-curto/`) e segue rigorosamente a estrutura abaixo:

```text
experimentos/
└── EXP-XXX-nome-curto/
    ├── hipotese.md          # O que estamos provando/refutando + critérios numéricos falsificáveis
    ├── src/                 # Código limpo, modular, testável e determinístico (seeds fixas)
    ├── resultados/
    │   ├── run_01/          # Dados brutos (.json/.csv) + gráficos (.png) da rodada 1 (IMUTÁVEL)
    │   └── run_02/          # Nova rodada se hiperparâmetros/escopo mudarem (nunca sobrescrever run_01)
    └── conclusao.md         # Análise honesta dos resultados, comparação vs. baselines e próximos passos
```

[EXP-101 · Escolha e suspensão do cache de regiões L1](EXP-101-cache/README.md)

[EXP-100 · Reuso exato de classificações L1 e políticas de substituição](EXP-100-regioes/README.md) · [Resultados e pior caso com seis chaves](EXP-100-regioes/conclusao.md)

[EXP-099 · Custo de confirmar a retomada da busca L1](EXP-099-retomada/README.md)

[EXP-098 · Adaptação da busca L1 entre lotes](EXP-098-fluxo/README.md)

[EXP-097 · Escolha local do plano de busca L1](EXP-097-plano/README.md)

[EXP-096 · Filtro de bytes para busca L1 exata](EXP-096-filtro/README.md)

[EXP-095 · Busca exata em blocos contíguos e intercalados](EXP-095-blocos/README.md)

[EXP-094 · Poda exata de distâncias L1 em consultas distintas](EXP-094-poda/README.md)

[EXP-093 · Consultas L1 em lote e memória reutilizável](EXP-093-lotes/README.md)

[EXP-092 · Estabilidade das medições e custo da escolha do plano X](EXP-092-medicoes/README.md)

[EXP-091 · Escolha de estratégia, pares reversíveis e contador de energia](EXP-091-adaptativo/README.md)

[EXP-090 · Custo das faixas horizontais no Core 0.8.1-dev](EXP-090-faixas/README.md) · [EXP-089 · Córtex Q16 e índice L1](EXP-089-cortex/README.md)

## Checklist Obrigatório de Todo Experimento

1. **Hipótese pré-registrada:** critérios numéricos de sucesso e falha definidos em `hipotese.md` antes da execução.
2. **Smoke tests & testes unitários:** verificação automática de estabilidade numérica (`NaN`-free), fluxo de gradiente e equivalência de limites antes do benchmark completo.
3. **Metadados automáticos no `.json`:**
   - `git_commit`
   - `timestamp`
   - `seeds`
   - `hardware` (CPU, GPU, RAM)
   - `versoes_bibliotecas`
   - `hiperparametros`
   - `tempo_execucao_segundos`
4. **Avaliação em inferência dura real:** sempre reportar métricas do operador discreto real e o gap em relação à relaxação diferenciável usada no treinamento.
5. **Preservação de resultados negativos:** falhas, divergências e derrotas para baselines são documentadas com diagnóstico causal completo.
