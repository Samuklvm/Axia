<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-ATIVO-D97757?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Mako Studio

**Linguagem de computação cognitiva `0-MUL` com IR SSA formal, proveniência estática e UI declarativa — e o Mako Studio, ecossistema desktop autônomo local-first escrito 100% em Axia com codec bijetivo Zero-Descarte `Axia-ZL0` e `Mako Omni-Evolution G3.5`.**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.7.5.md"><img src="https://img.shields.io/badge/Release-v0.7.5-D97757?style=flat-square&labelColor=141413" alt="Release v0.7.5"></a>
  <a href="experimentos/EXP-074-axia-zl0-wreath-lifting/resultados/run_01/resultado_exp074_run_01.json"><img src="https://img.shields.io/badge/EXP--074..081-8%2F8%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-074..081 8/8 PASS"></a>
  <a href="experimentos/EXP-061-hyperforge-zerodequant-60x/resultados/run_01/resultado_exp061_run_01.json"><img src="https://img.shields.io/badge/Hyper--Forge-EXP--061..065-22c55e?style=flat-square&labelColor=141413" alt="Hyper-Forge EXP-061..065"></a>
  <img src="https://img.shields.io/badge/Tests-446%20Passed%20%C2%B7%20111%20Files-22c55e?style=flat-square&labelColor=141413" alt="446 Passed">
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
  <img src="https://img.shields.io/badge/RAM%20G3.5-1.511%20MiB%20UMA-6CB8C6?style=flat-square&labelColor=141413" alt="RAM 1.511 MiB UMA">
</p>

<p align="center">
  <a href="docs/AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/%E2%9A%A1%20Novidades%20da%20Axia-Linguagem%2C%20IR%20SSA%20%26%20ZL0%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Novidades da Axia"></a>
  &nbsp;
  <a href="docs/MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/%F0%9F%8C%8A%20Novidades%20do%20Mako-Mako%20Studio%20%26%20G3.5%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Novidades do Mako"></a>
</p>

[O Ecossistema](#-o-ecossistema) · [Destaque v0.7.5](#-destaque--v075-auditoria-2929-axia-v08095-axia-zl0--mako-g35) · [Arquitetura](#-arquitetura) · [Quickstart](#-quickstart) · [Placar Científico](#-placar-científico-auditado) · [Mapa do Repo](#-mapa-do-repositório)

</div>

## Axia Core · compilador autônomo para Linux e Windows em x64 e ARM64

<div align="center">

**Axia Core 0.26.0-dev · Listas, probabilidades e memória do compilador**

[EXP-113](experimentos/EXP-113-listas/README.md#axia-pt) · [EXP-114](experimentos/EXP-114-softmax/README.md#axia-pt) · [EXP-115](experimentos/EXP-115-origem/README.md#axia-pt) · [API](axia/matematica/README.md#axia-pt) · [Resultados](experimentos/EXP-113-listas/conclusao.md) · [Windows x64](axia/bin/windows-x64/axia.exe)

</div>

Uma lista de 4.092 inteiros cresceu sem copiar os dados no teste isolado, com 49,74% menos bytes na arena. Duas listas intercaladas não tiveram ganho. O Core também passou a calcular softmax e a soma logarítmica de exponenciais e a guardar o caminho do arquivo uma vez por leitura.

**Axia Core 0.25.0-dev · Soma exata de valores f64 e recursão terminal direta** · [EXP-109](experimentos/EXP-109-soma/README.md#axia-pt) · [EXP-110](experimentos/EXP-110-literais/README.md#axia-pt) · [EXP-111](experimentos/EXP-111-utf16/README.md#axia-pt) · [EXP-112](experimentos/EXP-112-cauda/README.md#axia-pt)

A soma de `2^53, 1, 1, −2^53` agora pode devolver 2 mesmo quando as unidades se perderiam nas somas intermediárias. A nova operação passou em 5.155 casos com referência racional. O compilador também reutiliza o quadro de pilha na recursão terminal direta, junta textos com uma cópia final e reserva o espaço exato de caminhos UTF-16 no Windows.

**Axia Core 0.24.0-dev · Ordenação completa e preparo do filtro L1** · [EXP-107](experimentos/EXP-107-ordem/README.md#axia-pt) · [EXP-108](experimentos/EXP-108-filtro/README.md#axia-pt)

Em 4.096 linhas permutadas, a consulta com todos os IDs levou de 83,65% a 94,69% menos tempo que na 0.23 nos quatro sistemas testados. A estimativa depende da ordem de entrada. As três rodadas incluem as regressões em listas curtas e quase ordenadas.

**Axia Core 0.23.0-dev · Reuso de consultas desde o primeiro lote** · [EXP-105](experimentos/EXP-105-arranque/README.md#axia-pt) · [EXP-106](experimentos/EXP-106-lotes/README.md#axia-pt)

Em 1.024 consultas diferentes com quatro assinaturas recorrentes, o seletor reduziu as buscas de 68 para 4 em lotes de 64. Em 61 lotes com colisões, a reserva reduziu as buscas de 55 para 17 por lote com a mesma área de trabalho. As duas reduções dependem dos dados.

**Axia Core 0.22.0-dev · Quando a repetição engana o seletor L1** · [EXP-104](experimentos/EXP-104-sonda/README.md#axia-pt)

No teste de colisão com 1.024 consultas, a Axia evitou construir um mapa que não teria nenhum acerto. Quando quatro assinaturas se repetiram, manteve as 68 buscas em lotes de 64 e as 19 em chamadas individuais. A nova sonda usa os mesmos 64 bytes. Outra distribuição ainda pode induzir uma escolha cara.

**Axia Core 0.21.0-dev · Quando usar assinaturas L1** · [EXP-103](experimentos/EXP-103-selecao/README.md#axia-pt)

Em dois fluxos de 1.024 consultas, as primeiras 64 são iguais. Quando o reuso continua, o seletor da Axia faz 68 buscas completas. Quando termina, mantém o plano fixo e evita construir o mapa. O seletor é opcional. Uma previsão ruim pode aumentar o tempo, mas a fila só entrega IDs após conferir a chave exata.

**Axia Core 0.20.0-dev · Assinaturas exatas para buscas L1** · [EXP-102](experimentos/EXP-102-assinaturas/README.md#axia-pt)

Em uma base de 1.024 vetores, a Axia reduziu 32 coordenadas a 16 e respondeu a 1.024 consultas internas distintas com quatro buscas. A ordem dos dez vizinhos foi preservada até nas chamadas individuais. O ganho depende da estrutura das colunas e da repetição das assinaturas. A nova via é opcional. Cada assinatura inédita ainda exige uma busca. O preparo percorre os vetores distintos e pode custar mais que a economia.

**Revisão 2 do compilador** · Os exemplos de assinaturas em português e inglês geram o mesmo binário em cada um dos quatro destinos. O laço direto com `range` dispensa a lista intermediária. [PT ↔ EN](experimentos/EXP-102-assinaturas/conclusao.md#axia-pt)

O **Axia Core 0.19.0-dev** pode decidir a cada lote se vale a pena procurar respostas em cache. O novo `CacheL1` examina as bordas do lote e só prepara a caixa completa de índices grandes quando detecta repetições. Se as respostas saem antes de serem usadas, a Axia suspende as tentativas por até três lotes. [Dois eixos ocultos](experimentos/EXP-099-retomada/README.md#dois-eixos-ocultos) · [Exemplo em Axia](axia/matematica/README.md#seleção-automática-do-cache-l1) · [EXP-101](experimentos/EXP-101-cache/conclusao.md)

O **Axia Core 0.18.0-dev** reconhece consultas L1 diferentes que preservam a mesma ordem de vizinhos. O cache opcional guarda quatro respostas entre lotes. Em um rodízio de cinco regiões, a mudança de política reduziu as buscas de 1.536 para 388. No teste de retorno em Windows e Linux x64, o cache com proteção reduziu o tempo de 59,85% a 63,18% frente ao plano fixo. Sem acertos, custou de 25,99% a 28,06% a mais nesses dois sistemas. Os relatórios dos oito processos de cada plataforma ficam disponíveis nos artefatos da CI. [Exemplo em Axia](axia/matematica/README.md#busca-l1-por-regiões) · [EXP-100](experimentos/EXP-100-regioes/conclusao.md)

O **Axia Core 0.17.0-dev** conta quantas linhas os blocos podem descartar antes de classificar os vizinhos. Quando uma estratégia volta a funcionar, o fluxo pode confirmar a retomada em 16 buscas de teste. Se a evidência for insuficiente, ele faz a comparação completa. A bancada cobre agora 224 lotes e 143.360 IDs por método. [Como usar](axia/matematica/README.md#retomada-da-busca-por-blocos) · [EXP-099](experimentos/EXP-099-retomada/conclusao.md)

O **Axia Core 0.16.0-dev** aprende com os lotes de consultas já respondidos. Se o perfil muda, o novo `FluxoL1` pode suspender uma estratégia, testar outra e retomar a anterior. O plano original permanece disponível. O experimento compara os dois métodos em sete cenários, inclusive quando reaprender custa mais tempo do que manter o plano. [Exemplo em Axia](axia/matematica/README.md#fluxo-de-busca-l1) · [EXP-098](experimentos/EXP-098-fluxo/conclusao.md)

O **Axia Core 0.15.0-dev** escolhe como buscar vizinhos com base em uma amostra anterior, no tempo medido na máquina e no número previsto de lotes. O novo plano pode usar blocos, o filtro de bytes ou a busca padrão. Em 32 lotes Q16 no Linux x64 local, o tempo mediano do ciclo caiu de 4.508,5 para 2.290 µs, incluindo o preparo adicional. A escolha também tem custo e pode perder quando o perfil muda. [Exemplo em Axia](axia/matematica/README.md#plano-de-busca-l1) · [EXP-097](experimentos/EXP-097-plano/conclusao.md)

O **Axia Core 0.14.0-dev** ganhou uma segunda opção de busca L1 exata para vetores dispersos. Na base Q16 em que os blocos não eliminaram nenhuma linha, o filtro de bytes descartou 28.578 de 32.768 candidatos (87,21%) antes da distância completa. Todos os IDs e empates foram preservados. O filtro custa 16.448 bytes extras nessa base e seu preparo é medido separadamente. [Exemplo em Axia](axia/matematica/README.md#filtro-de-bytes) · [EXP-096](experimentos/EXP-096-filtro/conclusao.md)

O **Axia Core 0.13.0-dev** pode excluir blocos de 32 vetores antes de classificar os vizinhos. A busca preserva a ordem dos IDs nos empates. Nas cargas sintéticas de 2.048 linhas, a Axia dispensou 98,44% das linhas da classificação tanto com grupos contíguos quanto com fontes intercaladas. No controle Q16, manteve a busca padrão. Na CI, a busca foi de 3,86× a 8,73× mais rápida com dados agrupados e de 2,62× a 5,66× com dados intercalados, após o preparo. [Exemplo em Axia](axia/matematica/README.md#busca-por-blocos) · [EXP-095](experimentos/EXP-095-blocos/conclusao.md)

O **Axia Core 0.12.0-dev** pode encerrar uma distância L1 após 16 das 32 coordenadas, inclusive quando todas as consultas são diferentes. A bancada registra o trabalho evitado e verifica cada ID. A recomposição de grades em x64 agora trata quatro valores por iteração. Na CI, o lote de 64 consultas distintas levou de 54,34% a 70,44% menos tempo que na 0.11 nos quatro executores. [Como usar](axia/matematica/README.md#poda-exata) · [EXP-094](experimentos/EXP-094-poda/conclusao.md)

O **Axia Core 0.11.0-dev** prepara o índice L1 com vetores compactos e permite consultar em lote com memória reutilizável. A nova seção `[lotes_l1]` compara 64 consultas distintas com 8 repetidas em ciclos e confere todos os IDs. Na CI, o preparo do índice levou de 50,70% a 69,92% menos tempo que na 0.10. Com 8 consultas distintas em 64, o lote levou de 84,93% a 86,10% menos tempo que as chamadas individuais da própria 0.11. Sem repetições, a diferença ficou abaixo de 1% nos quatro executores. [Como usar](axia/matematica/README.md#consultas-em-lote) · [EXP-093](experimentos/EXP-093-lotes/conclusao.md)

O **Axia Core 0.10.0-dev** acelera a escolha do plano para faixas horizontais. A bancada verifica 69 séries de tempo, repete uma vez os grupos com oscilações e mantém todas as rodadas no TXT. Use `--confirmar` para repetir os 20 grupos. Nos quatro testes nativos da CI, o tempo mediano das faixas automáticas 64 × 1 caiu de 37,10% a 42,55% e o das buscas L1 com índice pronto caiu de 14,73% a 24,31% frente à 0.9. [Como ler o relatório](axia/README.md#qualidade-das-medições) · [EXP-092](experimentos/EXP-092-medicoes/conclusao.md)

O **Axia Core 0.9.0-dev** escolhe como pesquisar vetores e permite calibrar a escolha na própria máquina. No teste de 64 consultas L1 com o índice pronto, o tempo mediano caiu de 78,16% a 87,67% frente à 0.8.1 em Windows e Linux, nas arquiteturas x64 e ARM64. O Core também ganhou [pares reversíveis](axia/matematica/README.md#pares-reversíveis) e a [bancada](axia/README.md#medir-energia) aceita um contador de energia externo. [Medições e limites](experimentos/EXP-091-adaptativo/conclusao.md) · [Bancada Windows x64](axia/bin/windows-x64/bancada.exe)

O **Axia Core 0.8.1-dev** aplica em lote as bordas dos retângulos quando o seletor escolhe diferenças em X. Em Linux x64, a mediana para quatro lotes de faixas 64 × 1 caiu de 73 para 47 µs. A soma direta levou 79 µs. No Windows x64 da CI, o automático passou de 114 para 66 µs e venceu o direto em todas as 40 rodadas da nova versão. A escolha do plano e a reconstrução da grade entram no tempo. [Resultados e controles do EXP-090](experimentos/EXP-090-faixas/conclusao.md) · [Bancada para Windows x64](axia/bin/windows-x64/bancada.exe)

O **Axia Core 0.8.0-dev** já executa o [exemplo original de busca L1](axia_lang/examples/cortex_indice_l1.ax) sem alterar o fonte. O índice conserva os IDs e permite recuperar todas as linhas codificadas, na ordem original. Com 384 vetores distintos em 512 linhas, ocupou 57.368 bytes. Sem repetições, ocupou mais que uma matriz i32. O [EXP-089](experimentos/EXP-089-cortex/conclusao.md) registra as duas situações e separa tempo de busca, preparo e energia por tarefa. [Guia do perfil Q16](axia/matematica/README.md#córtex-q16-e-busca-l1).

O **Axia Core 0.7.0-dev** acompanha uma soma ponderada após cada alteração de uma grade. O [exemplo de seis setores](axia/matematica/projecoes.ax) mostra como obter o histórico e a grade final em uma chamada. No [EXP-088](experimentos/EXP-088-projecoes/README.md), obter 1.025 leituras levou 70,5 µs em Linux x64, contra 107 µs com a mesma fórmula escrita à mão e 19.450,5 µs relendo a grade a cada ajuste. Com apenas duas leituras, houve empate técnico. Veja os [controles, custos e limites](experimentos/EXP-088-projecoes/conclusao.md). · [Medições nas quatro plataformas](experimentos/EXP-088-projecoes/conclusao.md#medições-nativas-no-github)

A versão **0.6.0-dev** introduziu atualizações de grades de inteiros em lote. Se muitas regiões se sobrepõem, ele pode alterar só as bordas de cada região e reconstruir a grade uma vez. Para pontos isolados, usa a soma direta. O [EXP-087](experimentos/EXP-087-incidencia/README.md) compara os quatro métodos e o seletor automático. Nos [quatro testes nativos](experimentos/EXP-087-incidencia/conclusao.md#medições-nativas-no-github), o seletor ficou entre 35,73× e 39,42× mais rápido que a soma direta para 1.024 blocos de 64 × 48. Para pontos isolados, os tempos ficaram próximos. O [exemplo em Axia](axia/matematica/incidencia.ax) mostra também como acumular valores por coordenadas ou subconjuntos e recuperar os originais.

O Core reconhece quando uma regra de movimento pode ser calculada por uma fórmula afim. Na bancada de 4.096 estados, o índice de saltos encolheu de 32.770 para 520 bytes. O [EXP-086](experimentos/EXP-086-saltos-afins/README.md) compara o mesmo programa compilado pelas duas versões e mostra como verificar um ciclo inteiro.

O [EXP-085](experimentos/EXP-085-portabilidade/README.md) detalha a validação cruzada e a bancada portátil. O Core gera código para calcular derivadas de segunda ordem de polinômios e descobre quantos estados são necessários para prever uma observação de um sistema finito. O [guia de programação](axia/matematica/README.md) traz exemplos em Axia. O [EXP-084](experimentos/EXP-084-matematica-nativa/README.md) mede o desempenho e testa a conservação de energia em uma simulação e a representação compacta de pesos reais do projeto. A base de informação e reversibilidade está no [EXP-083](experimentos/EXP-083-reversibilidade-finita/README.md).

[Comece pelo Core](axia/README.md) para compilar programas de console e recompilar o compilador usando só Axia e o sistema operacional. A prévia inclui os executáveis de partida, os fontes `.ax` e [medições reproduzíveis](axia/MEDIDAS.md). O Mako Studio, a UI, o treinamento e os sensores continuam no caminho de compatibilidade descrito abaixo.

---

## ✦ O Ecossistema

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>⚡ Linguagem Axia (<code>.ax</code> · Cálculo ΔΦ · <code>v0.8–v0.9.5</code>)</h3>
      <p>Linguagem nativa e laboratório de sistemas projetada de primeiros princípios para segurança verificável e eficiência extrema em silício doméstico:</p>
      <ul>
        <li><b><code>Axia-IR</code> SSA &amp; <code>@no_mul</code> formal:</b> verificação estática em 2 passagens, <code>enum</code>/<code>match</code> exaustivo, tipos refinados, <code>?</code>, <code>@SoA</code> 64 B e auditoria <code>0-MUL</code> antes da emissão C99.</li>
        <li><b>Memória determinística Zero-Leak:</b> ARC + RAII + SSO (<code>≤ 23 B</code>) + Arenas <code>O(1)</code> (<code>≤ 3 MiB</code> RSS em daemons 24/7 via <code>std.win32</code>, sem GC).</li>
        <li><b>Codec Zero-Descarte <code>Axia-ZL0</code> &amp; <code>Hyper-Forge</code>:</b> bijeção <code>0-MUL</code> (<code>SHA-256</code> idêntico, <code>0</code> pesos descartados), <code>Zero-Temp IORING</code> e <code>PolyΔ Q24.8</code> + <code>@excelencia</code>.</li>
        <li><b>Proveniência &amp; Capacidades Lineares:</b> fluxo <code>[untrusted] @ io.web</code> bloqueado em compilação (anti-XSS), <code>ProvaPortao</code> de uso único e <code>Segredo&lt;T&gt;</code> DPAPI.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🌊 Mako Studio (<code>v0.7.5</code> · 100% em <code>.ax</code>)</h3>
      <p>O ambiente desktop autônomo da IA <b>Mako</b> sobre WebView2 (zero Electron, zero Node e <b>Zero-Zig</b> em runtime com 14 DLLs nativas pré-estampadas):</p>
      <ul>
        <li><b>29/29 achados da Auditoria UI zerados:</b> auditado via Chromium CDP headless com <code>0</code> <code>pageerror</code>, <code>0</code> HTTP 500, Modo Anônimo real (<code>delta = 0</code>), bloqueio anti-shell-injection e UI responsiva (<code>390×844</code> / <code>768×1024</code>).</li>
        <li><b><code>Mako Omni-Evolution G3.5</code> (10 domínios):</b> 10 cartuchos elásticos <code>.axed75</code> (<code>47,64 KiB</code> médios), roteador Top-4 <code>0-MUL</code>, destilação <code>Share</code> e portão <code>EEVEE</code> com rollback atômico conectados à aba Ciência.</li>
        <li><b>Inferência <code>1.511 MiB</code> UMA + <code>Mako obl 1.0</code>:</b> 69 camadas <code>KDA</code> (<code>207 MiB</code>) 100% residentes em RAM (<code>0 B</code> swap), shader <code>Shannonic tANS</code> Vega 7 e saída/raciocínio sem limites artificiais.</li>
        <li><b>Browser Study + Chrome Companion + <code>GameSense</code> + Auto-Update 1-Clique:</b> conexão direta ao seu Chrome, pausa cooperativa em jogos e atualização verificada por <code>SHA-256</code> direto da interface.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 🚀 Destaque — v0.7.5: Auditoria 29/29, Axia `v0.8–v0.9.5`, `Axia-ZL0` & `Mako Omni-Evolution G3.5`

> **Notas completas em 4 idiomas:** [`docs/RELEASE_NOTES_v0.7.5.md`](docs/RELEASE_NOTES_v0.7.5.md) · **Runner científico:** [`scripts/run_exp074_081.py`](scripts/run_exp074_081.py)

| Frente | Entregas Principais (`v0.7.5`) | Evidência Real Medida |
| :--- | :--- | :--- |
| **Mako Studio 29/29 & Zero-Zig** | 14 DLLs nativas pré-compiladas + manifesto [`.sha256`](axia_native/native_dll_manifest.json) ([`dll_loader.py`](axia_native/dll_loader.py)); bloqueio shell-injection (`A01`); Modo Anônimo `delta=0` (`C04`); auto-seed `proj_axia` + Orchestrator multi-projeto (`C02`); slider RAM até `1536 MiB` (`A03`); responsividade mobile/tablet (`A08`). | CDP Headless no Python embutido (`has_ziglang=false`): **`0` `pageerror`**, **`0` HTTP 500**, `13/13` seções de Configurações OK, `390×844` (`94%` compositor), `768×1024` (`86%`) |
| **Linguagem Axia `v0.8–v0.9.5`** | Bilinguismo PT-BR ↔ EN, `enum`/`match` exaustivo, tipos refinados, `?`, `@SoA` 64 B, [`Axia-IR` SSA](axia_lang/ir_ssa.py) com verificação `@no_mul` pré-C99, Arenas `O(1)`, `f32`/`f64`, [`std.win32`](axia_native/stdlib/win32_sys.c) + [`nexo_sensor_daemon.ax`](examples/nexo_sensor_daemon.ax), `axia build --release` estampado e [`PolyΔ Q24.8`](axia_lang/polydelta_layout.py). | [`test_axia_evolution_v08_v095.py`](axia_lang/tests/test_axia_evolution_v08_v095.py) + [`test_axia_native_nexo_and_g2_fix.py`](mako/tests/test_axia_native_nexo_and_g2_fix.py) **100% PASS** · `0` leak em 1M iterações |
| **Codec `Axia-ZL0` & `1.511 MiB` (`EXP-074..077`)** | Biblioteca C99/AVX2 [`axia_zl0_codec.c`](axia_forge/csrc/axia_zl0_codec.c) (`phi4` 16/16, `ulpack_phi16` 65.536/65.536, `[RWH]_4`, `givens_lift_fwd/inv`, `wavelet53`, fix `split1 >= 1`), orçamento [`g35_memory_budget.py`](axia_engine/g35_memory_budget.py), shader [`shannonic_tans_rwh4_vega7.wgsl`](axia_engine/shaders/shannonic_tans_rwh4_vega7.wgsl) e cartuchos `.axed75`. | **`0` MUL/DIV** no `.s` · **`0` pesos descartados (`SHA-256` exato)** · `1.511 MiB` com `207 MiB` KDA residente (`0 B` swap) · `.axed75` **`47,64 KiB`** médios (`MDM-OC diff = 0`) |
| **`Mako Omni-Evolution G3.5` (`EXP-078..081`)** | Orquestrador [`omni_orchestrator_g35.py`](mako_lab/omni_orchestrator_g35.py) cobrindo os **10 domínios cognitivos** (`01_code_prod`..`10_long_context_1m`), `RLCR Brier+Log`, `CyberGym-E2E` defensivo, `ProRubric+ArenaRL`, roteador Top-4 `0-MUL`, destilação `Share` e portão `EEVEE` em `/api/lab/omni`. | **4/4 PASS (`EXP-078..081`)** · `10/10` domínios promovidos · rollback atômico validado · pico **`112,7 MiB`** |

---

## 🧭 Arquitetura

```mermaid
flowchart LR
    subgraph LANG["Linguagem Axia (.ax · v0.8–v0.9.5)"]
        FE["Parser PT/EN · Typechecker 2-Pass<br/>enum/match · Proveniencia · @no_mul"]
        IR["Axia-IR SSA · Constant Fold · DCE<br/>Arenas O(1) · @SoA 64B · PolyDelta Q24.8"]
        NAT["Emissor C99/AVX2 · std.win32<br/>14 DLLs Estampadas (.sha256)"]
        FE --> IR --> NAT
    end

    subgraph STUDIO["Mako Studio v0.7.5 · 100% Axia (.ax)"]
        UI["mako_studio.ax · Portal DBSP<br/>Zero-Zig · Responsivo · 1-Click Update"]
        CORE["agente_mako.ax · Threads · Duet<br/>Browser HUD · GameSense · Mesh"]
        LAB["Mako Lab Omni-Evolution G3.5<br/>10 Cartuchos .axed75 · Top-4 · EEVEE"]
        UI <--> CORE
        CORE <--> LAB
    end

    subgraph FORGE["Hyper-Forge & Codec Axia-ZL0 (0-Descarte)"]
        HF["Zero-Dequant AVX2 + Vega 7<br/>Zero-Temp IORING · BitNest Tri-Plane"]
        ZL0["Axia-ZL0 0-MUL (SHA-256 Exato)<br/>Wreath MDL · [RWH]4 · Givens · tANS"]
        HF --> ZL0
    end

    subgraph ENGINE["Mako Overdrive G2 / G3.5 (1.511 MiB UMA)"]
        KDA["69 Camadas KDA em RAM (207 MiB)<br/>0 B Swap · Gate-Clamping tau=4096"]
        VEGA["Vega 7 WGSL 0-MUL<br/>PQ-LUT-16 Tiled + Shannonic tANS"]
        IO["4-SSD Striping (4,47 GiB/s)<br/>Kimi-K3.1 · MX4 · GGUF"]
        IO --> VEGA --> KDA
    end

    NAT --> STUDIO
    ZL0 --> IO
    CORE <--> KDA
```

---

## ⚡ Quickstart

```powershell
# 1. Instalar em modo editável (Python 3.10+; Windows x64 para AVX2 + WebView2)
pip install -e ".[desktop]"

# 2. Abrir o App Desktop Mako Studio v0.7.5 (100% .ax, Zero-Zig com DLLs pré-estampadas)
mako app

# 3. Compilar programa nativo Axia com Axia-IR SSA + estampa .sha256 (ex.: daemon Nexo <= 3 MiB)
axia build examples/nexo_sensor_daemon.ax --release
axia check mako/app/mako_desktop.ax

# 4. Planejar ou executar a Forja Split NVMe+SATA (compatível com --layers 19-23 e --storage-mode split)
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>

# Exercitar o índice L1 no interpretador com 64 consultas e conferência dos resultados
python -m axia_lang run axia_lang/examples/cortex_indice_l1.ax

# 5. Rodar a validação científica EXP-074..081 e a suíte completa isolada
python scripts/run_exp074_081.py
python scripts/run_all_tests.py
```

---

## 📊 Placar Científico Auditado

> **Honestidade epistêmica:** todos os artefatos brutos (`JSON`/`CSV`/`PNG`) vivem em [`experimentos/`](experimentos/README.md), com `EXP-001..065/resultados/` preservados bit-a-bit por `SHA-256`. Resultados parciais ou acima da meta (como `EXP-075` em fatia bruta não alinhada) são publicados com o mesmo rigor dos confirmados.

| Experimento | Release | Escopo | Resultado Auditado | Artefato |
| :--- | :---: | :--- | :--- | :--- |
| **`EXP-104`** | Core `0.22.0-dev` | Sonda L1 | 4.140 partições e 92.160 IDs por método na bancada. | [EXP-104](experimentos/EXP-104-sonda/README.md) |
| **`EXP-103`** | Core `0.21.0-dev` | Seleção de assinaturas L1 | 92.160 IDs por método e 154 expectativas exatas no modelo de custo. | [EXP-103](experimentos/EXP-103-selecao/README.md) |
| **`EXP-102`** | Core `0.20.0-dev` | Assinaturas L1 | 17.160 pares, 21.120 distâncias de consulta e 104.640 IDs conferidos em oito bases. | [Método](experimentos/EXP-102-assinaturas/README.md) |
| **`EXP-101`** | Core `0.19.0-dev` | Seleção automática do cache L1 | Preparação sob demanda, pausa por falta de acertos e ensaios com amostras enganosas. | [Método](experimentos/EXP-101-cache/README.md) |
| **`EXP-100`** | Core `0.18.0-dev` | Reuso de vizinhos por região | Projeção exata, cache de quatro respostas e comparação com o ótimo em sequências finitas. | [Método](experimentos/EXP-100-regioes/README.md) |
| **`EXP-099`** | Core `0.17.0-dev` | Retomada da busca por blocos | Sondagem sem ranking, comparação curta, retorno parcial e um limite de consultas em família finita. | [Método](experimentos/EXP-099-retomada/README.md) |
| **`EXP-098`** | Core `0.16.0-dev` | Adaptação da busca L1 entre lotes | Mudança de perfil, retomada, custos de decisão e verificação de 168 lotes. | [Método](experimentos/EXP-098-fluxo/README.md) |
| **`EXP-097`** | Core `0.15.0-dev` | Seleção local de busca L1 | Amostra separada, custo da decisão, ciclos completos e mudança do perfil de consultas. | [Método](experimentos/EXP-097-plano/README.md) |
| **`EXP-096`** | Core `0.14.0-dev` | Filtro de bytes em L1 | Limite inferior, valores extremos, custos de preparação e classificação exata. | [Método](experimentos/EXP-096-filtro/README.md) |
| **`EXP-095`** | Core `0.13.0-dev` | Busca L1 por blocos | Grupos contíguos e intercalados, com controle Q16 e desempate por ID. | [Método](experimentos/EXP-095-blocos/README.md) |
| **`EXP-094`** | Core `0.12.0-dev` | Poda exata de distâncias L1 | Corte após 16 coordenadas, com preservação da ordem e dos empates. | [Método](experimentos/EXP-094-poda/README.md) |
| **`EXP-093`** | Core `0.11.0-dev` | Lotes de consultas L1 | Validação, compactação e reutilização dos resultados exatos. | [Método](experimentos/EXP-093-lotes/README.md) |
| **`EXP-092`** | Core `0.10.0-dev` | Estabilidade e faixas horizontais | Repetição limitada por grupo, medianas e dispersão. | [Método](experimentos/EXP-092-medicoes/conclusao.md) |
| **`EXP-091`** | Core `0.9.0-dev` | Busca adaptativa e pares reversíveis | Medição separada de construção, busca e calibração. Energia depende de um contador externo. | [Resultados](experimentos/EXP-091-adaptativo/conclusao.md) |
| **`EXP-090`** | Core `0.8.1-dev` | Faixas horizontais | Tempo de faixas 64 × 1 caiu 42,1% no Windows x64 e 35,6% no Linux x64. | [Ensaio alternado](experimentos/EXP-090-faixas/conclusao.md) |
| **`EXP-089`** | Core `0.8.0-dev` | Córtex Q16 e índice L1 | 16.384 coordenadas restauradas e 1.920 IDs conferidos. O programa original roda sem carregar a DLL. | [Controles e limites](experimentos/EXP-089-cortex/conclusao.md) |
| **`EXP-088`** | Core `0.7.0-dev` | Leituras ponderadas e operações vetoriais | Com o mesmo programa de blocos de 64 × 48, a mediana do plano automático caiu de 94 para 28 µs em Linux x64. | [Medições e limites](experimentos/EXP-088-projecoes/conclusao.md) |
| **`EXP-087`** | Core `0.6.0-dev` | Atualizações retangulares e inversão de Möbius | 2.703.360 valores conferidos por execução. O seletor compara escritas na grade e inclui o custo de reconstrução. | [Medições e limites](experimentos/EXP-087-incidencia/conclusao.md) |
| **`EXP-082`** | `v0.7.5` | Índice L1 opcional para consultas repetidas em Q16 v5 e v6 | Tempo em lote 47,7% a 78,5% menor no índice de 2.600 linhas. Sem divergências nos 4 perfis. Com GCC e AVX2, o ganho no índice sem duplicatas ficou em 5,0% a 5,5%. | [Resultados e uso](experimentos/EXP-082-observacao-topk/indice_preparado.md) · [Primeiro filtro](experimentos/EXP-082-observacao-topk/conclusao.md) |
| **`EXP-078..081`** | `v0.7.5` | `Mako Omni-Evolution G3.5`: 10 domínios cognitivos, `RLCR Brier+Log`, `CyberGym-E2E`, `ProRubric+ArenaRL`, Top-4 `0-MUL`, destilação `Share` e portão `EEVEE` | **4/4 PASS** · `10/10` domínios promovidos · rollback atômico OK · pico **`112,7 MiB`** | [`EXP-081`](experimentos/EXP-081-g35-omni-integration-eevee/resultados/run_01/resultado_exp081_run_01.json) |
| **`EXP-074..077`** | `v0.7.5` | Codec Zero-Descarte `Axia-ZL0` (`0` MUL, `split1>=1`), auditoria honesta `bpw`, orçamento **`1.511 MiB`** (`207 MiB` KDA residente) + `Shannonic tANS` Vega 7 + 10 `.axed75` | **4/4 PASS** · `0` pesos descartados (`SHA-256` exato) · `R0` bruto `4,2981 bpw` / `R5` alinhado `0,3469 bpw` · `.axed75` `47,64 KiB` (`MDM-OC diff=0`) | [`EXP-074`](experimentos/EXP-074-axia-zl0-wreath-lifting/resultados/run_01/resultado_exp074_run_01.json) · [`EXP-076`](experimentos/EXP-076-kda-ram-shannonic-vega7/resultados/run_01/resultado_exp076_run_01.json) |
| **`EXP-061..065`** | `v0.7.4` | `Axia Hyper-Forge`: `Zero-Dequant` AVX2+Vega 7 (`>=60×`), `Zero-Temp IORING`, `BitNest Tri-Plane` `0,0 ULP`, permutação `P^T P = I` e canário Kimi `L0..L1` | **5/5 PASS** · `0 B` temp · `0` bits divergentes · `0` router flips | [`EXP-061`](experimentos/EXP-061-hyperforge-zerodequant-60x/resultados/run_01/resultado_exp061_run_01.json) · [`EXP-065`](experimentos/EXP-065-hyperforge-kimi-canary/resultados/run_01/resultado_exp065_run_01.json) |
| **`EXP-052`** | `v0.7.4` | `Mako Overdrive G2`: fix multi-linha `PQ-LUT-16` (`M_TILE=64`) na Vega 7, `KDA-DAG-WY`, `DCPV-3`, `TEV-DAG` e `Sheaf-H¹` `0-MUL` | **PASS** · `max_diff == 0` · `0` MUL no SPIR-V · `<= 1.536 MiB` | [`EXP-052`](experimentos/EXP-052-mako-overdrive-g2/resultados/run_01/resultado_exp052_run_01.json) |
| **`EXP-039`** | `v0.7.1` | Mako Lab Cronometrado (`4` fases + anti-zumbi), `IntentAmplifier` Anti-Slop, `Self-Upgrade` Worktree + Olhos Visual + `ChronoBoot` | **3/3 PASS** · `3/3` slop rejeitado · `0` JS/HTTP erros · rollback OK | [`conclusao.md`](experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md) |
| **`EXP-038`** | `v0.7.0` | Browser Visível Isolado (`<=2` abas, `--disable-gpu`), HUD `< 250 ms`, `GameSense`, `KnowledgeStore` + `@excelencia v2` | **3/3 PASS** · WS **`< 1 ms`** · RSS Jogo **`~42 MiB`** · DBSP BLAKE3 OK | [`conclusao.md`](experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md) |
| **`EXP-037`** | `v0.6.7` | Forja Anti-Crash (`seek/readinto`, RAM Watchdog `75%`, FP16, `≤4T`) + `kimi_k31_axpkg65` | **3/3 PASS** · RSS **`50,86 MiB`** · Tier-0 `cos ≥ 0,9931` · `896` experts | [`conclusao.md`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md) |
| **`EXP-036`** | `v0.6.6` | Endurecimento Total: forja streaming real, `MX4Engine ≤ 200 MiB`, `/api/status < 50 ms`, DBSP, Mesh | **3/3 PASS** · `0` fallback sintético · CIM real | [`conclusao.md`](experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md) |
| **`EXP-035`** | `v0.6.5` | LocalForge Split `72 GiB`, `MXFP6/T-CSD` 0-MUL AVX2+WGSL, `SC-SLBF-Delta`, Storage Livre | **8/8 PASS** · `0` bits divergentes no resume · `0-MUL` | [`conclusao.md`](experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md) |
| **`EXP-002..034`** | Base | Portões 1–7 (`Q16.16` 0-MUL `41,94M q/s`, `Verbatim-Δ`), Self-Hosting DDC (`EXP-030`), `PolyΔ` (`EXP-031`), `DFlash2` (`EXP-032`), `Axia-Mesh` (`EXP-033`), DPAPI (`EXP-034`) | **Suite histórica 100% íntegra** por `SHA-256` | [`experimentos/`](experimentos/README.md) |

---

## 📁 Mapa do Repositório

| Diretório | Responsabilidade |
| :--- | :--- |
| [`axia/`](axia/README.md) | Compilador autônomo de console, biblioteca de execução, [matemática](axia/matematica/README.md) e bancada portátil para Linux e Windows em x64 e ARM64. |
| [`axia_lang/`](axia_lang/) | Compilador `.ax` (`v0.8–v0.9.5`), [`ir_ssa.py`](axia_lang/ir_ssa.py) (`Axia-IR` SSA + `@no_mul`), verificador estático 2-passagens, [`polydelta_layout.py`](axia_lang/polydelta_layout.py), compilador `Portal DBSP`, runtime e CLI (`axia`). |
| [`axia_native/`](axia_native/) | Emissor C99/AVX2 zero-leak (ARC+Arena+SSO), [`dll_loader.py`](axia_native/dll_loader.py) + [`native_dll_manifest.json`](axia_native/native_dll_manifest.json) (14 DLLs Zero-Zig), [`stdlib/win32_sys.c`](axia_native/stdlib/win32_sys.c) e Self-Hosting DDC. |
| [`axia_forge/`](axia_forge/) | **Hyper-Forge & Codec `Axia-ZL0`:** [`axia_zl0_codec.c`](axia_forge/csrc/axia_zl0_codec.c) (`0-MUL` bijetivo), [`axia_zl0.py`](axia_forge/axia_zl0.py) (`.axed75` + Wreath MDL), [`hyper_forge.py`](axia_forge/hyper_forge.py), `Zero-Temp IORING` e `LocalForge` Split. |
| [`axia_engine/`](axia_engine/) | **Mako Overdrive G2/G3.5 & Governança:** [`g35_memory_budget.py`](axia_engine/g35_memory_budget.py) (`1.511 MiB`, KDA residente), shaders WGSL `0-MUL` (`pqlut16_wave64_lds_0mul.wgsl`, `shannonic_tans_rwh4_vega7.wgsl`), `kimi_v65_engine.py`, `GameSense`, `FluxoAV`, `ChronoBoot`. |
| [`mako_lab/`](mako_lab/) | **`Mako Omni-Evolution G3.5`:** [`omni_orchestrator_g35.py`](mako_lab/omni_orchestrator_g35.py) — 10 verificadores de domínio, `RLCR Brier+Log`, roteador Top-4 `0-MUL`, destilação `Share` e portão `EEVEE`. |
| [`mako/`](mako/) | **Mako Studio (`v0.7.5`, 100% `.ax`):** [`mako_desktop.ax`](mako/app/mako_desktop.ax), [`mako_studio.ax`](mako/ui/mako_studio.ax), [`agente_mako.ax`](mako/core/agente_mako.ax), Threads, Duet, Mesh, plugins e suítes de teste. |
| [`axia_research/`](axia_research/) · [`axia_connectors/`](axia_connectors/) · [`axia_mesh/`](axia_mesh/) | Mako Browser Study (CDP + Chrome Companion HUD Manifest V3), `KnowledgeStore`, Cofre Windows DPAPI (`Segredo<T>`), GitHub/SonarCloud e `MLS-Diode`. |
| [`experimentos/`](experimentos/README.md) · [`docs/`](docs/manifesto.md) · [`scripts/`](scripts/) | Acervo científico (`EXP-001`–`EXP-099`), Release Notes, [`build_all_native_dlls.py`](scripts/build_all_native_dlls.py), [`run_all_tests.py`](scripts/run_all_tests.py) e [`check_readme_links.py`](scripts/check_readme_links.py). |
| [`axia_barriers/`](axia_barriers/README.md) | Controle das **811** barreiras filtradas (`Barreiras_Axia_Filtradas.txt`) com auditoria de 7 camadas (L1–L7), prioridade estratégica P1–P7 e classificação honesta (`VERIFIED_BROKEN`, `VERIFIED_PARADIGM_SHIFT`, `VERIFIED_FRONTIER_LIMIT`). Fonte única da verdade; regras em `axia_barriers/DIRECTIVES.md`. |

---

## 🧱 Barreiras — Controle e Verificação

[`axia_barriers/`](axia_barriers/README.md) acompanha os **811** itens de `Barreiras_Axia_Filtradas.txt` (`B-0001`…`B-0811`) em 8 seções e 7 prioridades (P1 Seções 1–2 → P2 Seção 5 → P3 Seção 6 → P4 Seção 3 → P5 Seção 4 → P6 Seção 8 → P7 Seção 7). Cada item só muda para `VERIFIED_BROKEN`, `VERIFIED_PARADIGM_SHIFT` ou `VERIFIED_FRONTIER_LIMIT` quando `audit_barrier.py` executa e aprova as **7 camadas** com evidência bruta em disco (L1 especificação, L2 simbólica SymPy/Z3, L3 mpmath 100 dps + intervalo + dupla via, L4 adversarial ≥1.000 casos com seed, L5 implementação real no núcleo Axia, L6 benchmark Tipo A/B, L7 regressão global). Regras oficiais em [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md) e [`AGENTS.md`](AGENTS.md).

| Barreira | Status | Prova |
| :--- | :--- | :--- |
| `B-0001` — Limite de Koomey | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0001/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0001/REPORT.md) |
| `B-0002` — Barreira Térmica (Dark Silicon) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0002/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0002/REPORT.md) |
| `B-0003` — Limite de Bremermann (enunciado clássico vs Margolus-Levitin) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0003/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0003/REPORT.md) |
| `B-0004` — Gargalo de Von Neumann (Memory Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0004/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0004/REPORT.md) |
| `B-0005` — Lei de Amdahl | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0005/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0005/REPORT.md) |
| `B-0006` — Lei de Gustafson | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0006/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0006/REPORT.md) |
| `B-0007` — Lei de Amdahl Estendida para Sistemas Assimétricos / Heterogêneos (Hill-Marty) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0007/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0007/REPORT.md) |
| `B-0008` — Lei de Amdahl Térmica (Esmaeilzadeh et al.) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0008/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0008/REPORT.md) |
| `B-0009` — Fim da Escala de Dennard | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0009/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0009/REPORT.md) |
| `B-0010` — Aritmética de Ponto Flutuante (Padrão IEEE 754) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0010/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0010/REPORT.md) |
| `B-0011` — Teoria do Caos e Sensibilidade às Condições Iniciais (amplificação por erro de ponto flutuante) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0011/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0011/REPORT.md) |
| `B-0012` — Fadiga de Escrita (Write Endurance) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0012/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0012/REPORT.md) |
| `B-0013` — Rowhammer (Interferência Eletromagnética em DRAM) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0013/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0013/REPORT.md) |
| `B-0014` — Escassez de Dados Humanos de Alta Qualidade (Data Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0014/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0014/REPORT.md) |
| `B-0015` — Limite de Potência e Rede Elétrica (Power Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0015/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0015/REPORT.md) |
| `B-0016` — Barreira de Intensidade Aritmética em Batch-Size 1 (Inferência Local Limitada por Banda) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0016/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0016/REPORT.md) |
| `B-0017` — Teto de Largura de Banda Single-Channel vs Dual-Channel DRAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0017/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0017/REPORT.md) |
| `B-0018` — Contenção do Controlador de Memória Integrado em APUs (IMC Arbitration Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0018/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0018/REPORT.md) |
| `B-0019` — Sobrecarga de Alocação e Paginação GTT / Carve-Out em Memória Compartilhada CPU-iGPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0019/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0019/REPORT.md) |
| `B-0020` — Orçamento Térmico e de Potência Compartilhado CPU-iGPU no Mesmo Die (Shared Package Power Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0020/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0020/REPORT.md) |
| `B-0021` — Gargalo de Barramento Chipset-CPU (DMI / FCH Link Saturation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0021/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0021/REPORT.md) |
| `B-0022` — Estrangulamento por Largura de Faixas PCIe x4 / x8 em Placas de Entrada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0022/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0022/REPORT.md) |
| `B-0023` — Parede de Velocidade e Fila Única de SSDs SATA III (Limite AHCI ~550 MB/s / QD32) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0023/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0023/REPORT.md) |
| `B-0024` — Penhasco de Desempenho Pós-Cache pSLC em SSDs TLC / QLC Econômicos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0024/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0024/REPORT.md) |
| `B-0025` — Thrashing de Tabela L2P em SSDs DRAM-Less sob Leitura Aleatória de Pesos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0025/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0025/REPORT.md) |
| `B-0026` — Penhasco de Capacidade de Cache L3 Reduzido em APUs e CPUs de Entrada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0026/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0026/REPORT.md) |
| `B-0027` — Imposto de Emulação em Software de AVX-512 / AMX / VNNI / BF16 / FP8 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0027/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0027/REPORT.md) |
| `B-0028` — Teto FMA Escalar/Vetorial na Ausência de Tensor / Matrix Cores Dedicados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0028/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0028/REPORT.md) |
| `B-0029` — Gargalo de Largura de Barramento de Memória Estreito (64-bit / 128-bit Bus Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0029/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0029/REPORT.md) |
| `B-0030` — Penhasco de Latência de Swap em Disco (Major Page Fault Storm / Swap Thrashing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0030/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0030/REPORT.md) |
| `B-0031` — Desgaste Prematuro de TBW em SSDs sob Offloading e Swapping Contínuo de IA | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0031/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0031/REPORT.md) |
| `B-0032` — Starvation de CPU por Compressão de Memória em Hardware Fraco (zRAM CPU Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0032/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0032/REPORT.md) |
| `B-0033` — Expulsão de Page Cache do SO por Streaming de Arquivos Maiores que a RAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0033/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0033/REPORT.md) |
| `B-0034` — Amplificação de Leitura de Setor 4 KiB em Acessos Esparsos a Pesos Out-of-Core | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0034/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0034/REPORT.md) |
| `B-0035` — Penhasco de Troca de Especialistas em MoE Out-of-Core (Expert Thrashing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0035/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0035/REPORT.md) |
| `B-0036` — Lei de Zipf no Carregamento de Especialistas MoE (Long-Tail Disk I/O Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0036/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0036/REPORT.md) |
| `B-0037` — Latência de Carregamento a Frio de Modelos Multi-Gigabyte do Disco (Cold Load Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0037/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0037/REPORT.md) |
| `B-0038` — Overhead de Duplo Buffering na RAM em Prefetch Assíncrono de Camadas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0038/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0038/REPORT.md) |
| `B-0039` — Saturação de CPU de Baixo IPC na Descompressão em Tempo Real (Zstd / LZ4 / Oodle Decode Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0039/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0039/REPORT.md) |
| `B-0040` — Dependência Serial de Fluxo de Bits em Decodificação Huffman / ANS sob SIMD | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0040/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0040/REPORT.md) |
| `B-0041` — Gargalo de Instruções Gather em Lookup Tables para Aritmética 0-MUL / Quantização Vetorial | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0041/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0041/REPORT.md) |
| `B-0042` — Thrashing de Cache L1D por Tabelas de Busca (LUT Footprint Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0042/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0042/REPORT.md) |
| `B-0043` — Imposto de Desempacotamento de Bits Sub-Byte (Sub-Byte Bit-Unpacking Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0043/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0043/REPORT.md) |
| `B-0044` — Sobrecarga de Desquantização Dinâmica em Tempo de Execução (Dequantization Compute Tax) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0044/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0044/REPORT.md) |
| `B-0045` — Tradeoff Tamanho de Grupo vs Overhead de Metadados de Escala em Quantização Sub-4-Bit | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0045/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0045/REPORT.md) |
| `B-0046` — Parede de Precisão do Acumulador em GEMV/GEMM de Baixíssima Precisão (INT2 / INT4) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0046/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0046/REPORT.md) |
| `B-0047` — Degradação de Emulação de Ray Tracing em Software Sem RT Cores | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0047/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0047/REPORT.md) |
| `B-0048` — Imposto de Tradução de APIs Gráficas (DXVK / VKD3D / MoltenVK / ANGLE Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0048/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0048/REPORT.md) |
| `B-0049` — Overhead de Tradução Binária de ISA (x86-para-ARM / Rosetta / Box64 / QEMU Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0049/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0049/REPORT.md) |
| `B-0050` — Overhead de Virtualização e Tradução OpenGL-Vulkan em Emuladores Android no Desktop | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0050/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0050/REPORT.md) |
| `B-0051` — Bloat Multi-Processo de Aplicativos Electron / Chromium / WebView | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0051/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0051/REPORT.md) |
| `B-0052` — Serialização na Thread Principal de UI e Motores de Jogos (Main-Thread Bottleneck) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0052/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0052/REPORT.md) |
| `B-0053` — Penalidade de Memória de Segurança Baseada em Virtualização (VBS / HVCI Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0053/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0053/REPORT.md) |
| `B-0054` — Latência DPC / ISR e Conflito de Interrupções em Drivers de Áudio e Vídeo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0054/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0054/REPORT.md) |
| `B-0055` — Imposto de I/O de Drivers de Minifiltro e Antivírus em Tempo Real | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0055/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0055/REPORT.md) |
| `B-0056` — Sobrecarga de Cópia de Buffer em Compositores de Janelas (DWM / Wayland) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0056/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0056/REPORT.md) |
| `B-0057` — Latência de Despertar de Estados de Economia de Barramento (ASPM / L1 Substates) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0057/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0057/REPORT.md) |
| `B-0058` — Estouro de Buffer de Tiles On-Chip em GPUs Tile-Based (TBDR Spill to DRAM) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0058/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0058/REPORT.md) |
| `B-0059` — Penhasco de Overdraw de Transparências em iGPUs e GPUs Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0059/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0059/REPORT.md) |
| `B-0060` — Pop-In e Fallback de Mipmaps sob Pouca VRAM (VRAM Eviction Thrashing) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0060/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0060/REPORT.md) |
| `B-0061` — Penalidade de Transferência de Texturas via Memória Compartilhada Sem Resizable BAR | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0061/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0061/REPORT.md) |
| `B-0062` — Explosão de Memória de Cache de Shaders Descomprimidos em RAM e Disco | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0062/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0062/REPORT.md) |
| `B-0063` — Travamentos por Coleta de Lixo em Motores Gerenciados (Micro-Stutter de GC em C#/Script) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0063/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0063/REPORT.md) |
| `B-0064` — Parede de Memória de Entidades em Mundos Abertos Densos (Entity Memory Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0064/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0064/REPORT.md) |
| `B-0065` — Degradação de Estabilidade Física sob Baixa Taxa de Sub-Steps em CPUs Lentas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0065/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0065/REPORT.md) |
| `B-0066` — Limite de Heap de 4 GB em WASM32 e Runtimes de Navegador | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0066/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0066/REPORT.md) |
| `B-0067` — Overhead de Validação de Shaders e Cópias de Buffer em WebGPU / WebGL | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0067/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0067/REPORT.md) |
| `B-0068` — Encerramento por Falta de Memória em Sistemas Móveis (LMK / Jetsam Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0068/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0068/REPORT.md) |
| `B-0069` — Fallback de Operadores Não-Suportados de NPUs de Borda para CPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0069/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0069/REPORT.md) |
| `B-0070` — Imposto de Transposição de Layout de Tensores (NCHW vs NHWC / Blocked Layout) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0070/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0070/REPORT.md) |
| `B-0071` — Fragmentação de Buffers de Ativação sob Comprimentos Dinâmicos | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0071/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0071/REPORT.md) |
| `B-0072` — Falhas de Guarda e Recompilação de Grafos Dinâmicos (torch.compile Guard Misses) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0072/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0072/REPORT.md) |
| `B-0073` — Drenagem Exponencial de Bateria e Thermal Soak em Inferência Móvel Contínua | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0073/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0073/REPORT.md) |
| `B-0074` — Saturação de Malha Interconnect de SoC (AXI / ACE / CHI Fabric Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0074/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0074/REPORT.md) |
| `B-0075` — Penalidade de Coerência em Software Sem Snooping de Hardware em DMA | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0075/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0075/REPORT.md) |
| `B-0076` — Limite de Janela em Núcleos In-Order (Cortex-A5x / Atom Stall Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0076/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0076/REPORT.md) |
| `B-0077` — Imposto de Emulação Soft-Float e Divisão Sem Unidade Dedicada | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0077/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0077/REPORT.md) |
| `B-0078` — Teto de Capacidade de SRAM Scratchpad / TCM em NPUs e DSPs | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0078/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0078/REPORT.md) |
| `B-0079` — Latência de Despacho e Troca de Contexto em Aceleradores Locais (NPU/DSP Dispatch Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0079/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0079/REPORT.md) |
| `B-0080` — Sobrecarga de Descritores em Scatter-Gather DMA Não-Contíguo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0080/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0080/REPORT.md) |
| `B-0081` — Desperdício de Alinhamento de Página de 4 KiB em mmap de Arquivos Fracionados | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0081/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0081/REPORT.md) |
| `B-0082` — Imposto de Cópia Dupla em I/O Buffered vs O_DIRECT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0082/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0082/REPORT.md) |
| `B-0083` — Latência de Saída de Estados APST em SSDs NVMe | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0083/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0083/REPORT.md) |
| `B-0084` — Overhead de Encapsulamento de Protocolo USB (BOT / UASP Bandwidth Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0084/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0084/REPORT.md) |
| `B-0085` — Parede de Decodificação de Vídeo em Software (AV1 / VVC Sem Decodificador Dedicado) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0085/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0085/REPORT.md) |
| `B-0086` — Custo de Conversão de Espaço de Cor YUV-para-RGB em CPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0086/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0086/REPORT.md) |
| `B-0087` — Gargalo de Escalonamento HiDPI e Blitting 4K em iGPUs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0087/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0087/REPORT.md) |
| `B-0088` — Imposto de Fill-Rate em Desfoque e Transparência de Janelas (Backdrop Filter Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0088/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0088/REPORT.md) |
| `B-0089` — Layout Thrashing por Reflow e Repaint Síncrono em Árvores DOM | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0089/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0089/REPORT.md) |
| `B-0090` — Parede de Parsing e Hidratação de Bundles JavaScript na Thread Principal | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0090/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0090/REPORT.md) |
| `B-0091` — Overhead de IPC e Serialização entre Processos em Motores Web (Mojo / Chromium) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0091/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0091/REPORT.md) |
| `B-0092` — Desperdício de Memória UTF-16 vs UTF-8 em Runtimes Gerenciados | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0092/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0092/REPORT.md) |
| `B-0093` — Barreira de Busca em Arquivos Sólidos Comprimidos (Solid Archive Seek Wall — 7z/tar.xz) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0093/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0093/REPORT.md) |
| `B-0094` — Amplificação de Descompressão em Blocos Grandes sob Leituras Pontuais | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0094/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0094/REPORT.md) |
| `B-0095` — Falha de Cache de Dicionários de Compressão Compartilhados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0095/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0095/REPORT.md) |
| `B-0096` — Imposto de Verificação Criptográfica e Assinatura na Carga de Binários | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0096/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0096/REPORT.md) |
| `B-0097` — Sobrecarga de Troca de Contexto em Sistemas de Arquivos FUSE e OverlayFS | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0097/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0097/REPORT.md) |
| `B-0098` — Contenção de Lock Global de Heap em Threads de Streaming de Ativos | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0098/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0098/REPORT.md) |
| `B-0099` — Expansão para RGBA8 na Ausência de Suporte de Hardware a ASTC/ETC2/BCn | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0099/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0099/REPORT.md) |
| `B-0100` — Parede de Atlas de Glifos e Fontes CJK (MSDF / SDF Texture Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0100/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0100/REPORT.md) |
| `B-0101` — Gargalo de Tesselação Vetorial de UI 2D em CPU | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0101/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0101/REPORT.md) |
| `B-0102` — Penhasco de Precisão em Z-Buffer de 16 Bits em Dispositivos Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0102/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0102/REPORT.md) |
| `B-0103` — Parede de Banda no Resolve de MSAA Fora de Memória On-Tile | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0103/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0103/REPORT.md) |
| `B-0104` — Sangramento de Bordas em Filtragem Bilinear de Texture Atlases (Texture Bleeding) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0104/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0104/REPORT.md) |
| `B-0105` — Colapso de Fill-Rate por Overdraw de Partículas Volumétricas em Câmera Próxima | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0105/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0105/REPORT.md) |
| `B-0106` — Custo de Skinning Acima de 4 Ossos por Vértice | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0106/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0106/REPORT.md) |
| `B-0107` — Quebra de Instancing por Divergência de Materiais e Estados de Pipeline | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0107/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0107/REPORT.md) |
| `B-0108` — Stall de Sincronização GPU-para-CPU em Queries de Oclusão Dinâmica | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0108/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0108/REPORT.md) |
| `B-0109` — Latência de Fila de Quadros Pré-Renderizados em Drivers Gráficos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0109/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0109/REPORT.md) |
| `B-0110` — Instabilidade de Precisão mediump (FP16) em Shaders Móveis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0110/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0110/REPORT.md) |
| `B-0111` — Emulação Custosa de Geometry/Tessellation Shaders em Arquiteturas Sem Hardware Dedicado | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0111/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0111/REPORT.md) |
| `B-0112` — Falha de Adormecimento de Ilhas Físicas em Colisões Contínuas (Physics Island Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0112/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0112/REPORT.md) |
| `B-0113` — Imposto de Reamostragem em Misturadores de Áudio em Software (WASAPI / PipeWire) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0113/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0113/REPORT.md) |
| `B-0114` — Degradação de Desempenho em RAM Assimétrica (Modo Flex Dual/Single-Channel) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0114/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0114/REPORT.md) |
| `B-0115` — Contenção de Interrupções MSI-X em CPUs com Poucos Núcleos Físicos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0115/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0115/REPORT.md) |
| `B-0116` — Limite de Profundidade de Pilha de Chamadas em Shaders de Compute Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0116/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0116/REPORT.md) |
| `B-0117` — Bloat de Memória de Bibliotecas Dinâmicas Não-Paginadas e Relocações PIC/PLT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0117/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0117/REPORT.md) |
| `B-0118` — Overhead de Emulação de Camadas de Compatibilidade (Wine / Proton / WSL2 Memory Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0118/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0118/REPORT.md) |
| `B-0119` — Modelo Roofline (Intensidade Aritmética vs Largura de Banda) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0119/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0119/REPORT.md) |
| `B-0120` — Parede de ILP (Instruction-Level Parallelism Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0120/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0120/REPORT.md) |
| `B-0121` — Parede de Frequência (Frequency Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0121/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0121/REPORT.md) |
| `B-0122` — Regra de Pollack (Pollack's Rule) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0122/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0122/REPORT.md) |
| `B-0123` — Regra de Rent (Rent's Rule) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0123/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0123/REPORT.md) |
| `B-0124` — Lei de Grosch / Lei de Grosch Invertida | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0124/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0124/REPORT.md) |
| `B-0125` — Lei de Kryder | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0125/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0125/REPORT.md) |
| `B-0126` — Lei de Edholm | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0126/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0126/REPORT.md) |
| `B-0127` — Lei de Nielsen | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0127/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0127/REPORT.md) |
| `B-0128` — Lei de Joy | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0128/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0128/REPORT.md) |
| `B-0129` — Lei de Patterson (Latência vs Largura de Banda) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0129/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0129/REPORT.md) |
| `B-0130` — Lei de Huang | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0130/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0130/REPORT.md) |
| `B-0131` — Regra I/O-CPU de Amdahl | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0131/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0131/REPORT.md) |
| `B-0132` — Lei de Memória-por-MIPS de Amdahl | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0132/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0132/REPORT.md) |
| `B-0133` — Regra dos 5 Minutos de Gray | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0133/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0133/REPORT.md) |
| `B-0134` — Hierarquia de Memória e Latência de Cache (L1/L2/L3/DRAM/NVM) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0134/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0134/REPORT.md) |
| `B-0135` — Tráfego de Coerência de Cache (MESI / MOESI / Directory Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0135/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0135/REPORT.md) |
| `B-0136` — Falso Compartilhamento (False Sharing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0136/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0136/REPORT.md) |
| `B-0137` — Cache Thrashing e Conflitos de Associatividade | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0137/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0137/REPORT.md) |
| `B-0138` — Conflito de Conjunto em Cache de Potência de 2 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0138/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0138/REPORT.md) |
| `B-0139` — Poluição de Banda por Prefetcher | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0139/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0139/REPORT.md) |
| `B-0140` — Poluição de Cache por Streaming | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0140/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0140/REPORT.md) |
| `B-0141` — Tráfego Read-For-Ownership (RFO / Write-Allocate) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0141/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0141/REPORT.md) |
| `B-0142` — Desperdício de Granularidade de Linha de 64 Bytes | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0142/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0142/REPORT.md) |
| `B-0143` — TLB Miss / TLB Thrashing / Page Walk Overhead | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0143/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0143/REPORT.md) |
| `B-0144` — Caminhada de Paginação de 5 Níveis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0144/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0144/REPORT.md) |
| `B-0145` — Caminhada de Página 2D em Virtualização Aninhada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0145/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0145/REPORT.md) |
| `B-0146` — Tempestade de IPI de TLB Shootdown Multi-Core | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0146/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0146/REPORT.md) |
| `B-0147` — Thrashing de TLB em IOMMU / SMMU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0147/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0147/REPORT.md) |
| `B-0148` — Sobrecarga de Page Fault e Swapping | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0148/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0148/REPORT.md) |
| `B-0149` — Modelo de Conjunto de Trabalho de Denning (Working Set Thrashing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0149/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0149/REPORT.md) |
| `B-0150` — Fragmentação de Memória Interna e Externa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0150/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0150/REPORT.md) |
| `B-0151` — Stalls de Desfragmentação e Divisão de Transparent Huge Pages (THP) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0151/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0151/REPORT.md) |
| `B-0152` — Stalls de Compactação de Memória Física | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0152/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0152/REPORT.md) |
| `B-0153` — Direct Reclaim e OOM Thrashing | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0153/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0153/REPORT.md) |
| `B-0154` — Pausas e Sobrecarga de Garbage Collection | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0154/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0154/REPORT.md) |
| `B-0155` — Taxa de Barreira de Escrita em GC Concorrente | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0155/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0155/REPORT.md) |
| `B-0156` — Overhead de Barreiras de Leitura em GC Compactador | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0156/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0156/REPORT.md) |
| `B-0157` — Falha de Promoção em GC Generacional (Tenuring Failure) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0157/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0157/REPORT.md) |
| `B-0158` — Contenção de Locks, Mutexes e Spinlocks | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0158/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0158/REPORT.md) |
| `B-0159` — Inversão de Prioridade (Priority Inversion) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0159/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0159/REPORT.md) |
| `B-0160` — Deadlock, Livelock e Starvation | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0160/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0160/REPORT.md) |
| `B-0161` — Efeito Comboio em Locks (Lock Convoy) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0161/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0161/REPORT.md) |
| `B-0162` — Latência de Acordar Futexes sob Alta Contenção | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0162/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0162/REPORT.md) |
| `B-0163` — Contenção de Lock de Tabela de Páginas (mmap_lock) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0163/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0163/REPORT.md) |
| `B-0164` — Contenção de Lock Global do Alocador de Páginas (Zone Lock) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0164/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0164/REPORT.md) |
| `B-0165` — Contenção de Fila de Execução em Escalonadores Globais (Runqueue Lock) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0165/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0165/REPORT.md) |
| `B-0166` — Contenção de Locks em VFS / Inode / Dentry | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0166/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0166/REPORT.md) |
| `B-0167` — Problema ABA em Algoritmos Lock-Free | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0167/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0167/REPORT.md) |
| `B-0168` — Sobrecarga de Barreiras de Memória e Ordenação Fraca (Memory Barriers / Fences / SC vs TSO / RMO) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0168/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0168/REPORT.md) |
| `B-0169` — Sobrecarga de Troca de Contexto (Context Switch Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0169/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0169/REPORT.md) |
| `B-0170` — Custo de Frio de Cache em Migração de Threads | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0170/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0170/REPORT.md) |
| `B-0171` — Penalidade de Erro de Predição de Desvio (Branch Misprediction Penalty) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0171/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0171/REPORT.md) |
| `B-0172` — Colapso de Preditor de Desvio (BTB / TAGE Capacity e Aliasing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0172/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0172/REPORT.md) |
| `B-0173` — Misprediction de Desvio Indireto em Interpretadores de Bytecode | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0173/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0173/REPORT.md) |
| `B-0174` — Conflitos de Pipeline (RAW, WAR, WAW Hazards) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0174/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0174/REPORT.md) |
| `B-0175` — Gargalo de Front-End (Fetch / Decode / Rename Width) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0175/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0175/REPORT.md) |
| `B-0176` — Contenção de Portas de Execução e Loop Wakeup-Select | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0176/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0176/REPORT.md) |
| `B-0177` — Limite de Janela de Reordenamento (ROB / Issue Queue / LSQ Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0177/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0177/REPORT.md) |
| `B-0178` — Pressão de Registradores e Custo de Spill/Fill | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0178/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0178/REPORT.md) |
| `B-0179` — Saturação de Buffer de Reordenação em Misses Encadeados (MLP Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0179/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0179/REPORT.md) |
| `B-0180` — Saturação de Anel Coerente (Ring Bus Saturation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0180/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0180/REPORT.md) |
| `B-0181` — Desequilíbrio de Tráfego em Malha 2D Mesh (Center Congestion) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0181/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0181/REPORT.md) |
| `B-0182` — Latência Cross-CCX / Cross-CCD em Interconexões de Chiplets | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0182/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0182/REPORT.md) |
| `B-0183` — Contenção de Diretório, Snoop Broadcast Storm e Snoop Filter Overflow | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0183/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0183/REPORT.md) |
| `B-0184` — Falha de Store-to-Load Forwarding e 4K Aliasing | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0184/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0184/REPORT.md) |
| `B-0185` — Conflito de Banco em Cache L1D | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0185/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0185/REPORT.md) |
| `B-0186` — Exaustão de MSHR / Line Fill Buffer | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0186/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0186/REPORT.md) |
| `B-0187` — Stall de Drenagem de Write Combining Buffer | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0187/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0187/REPORT.md) |
| `B-0188` — Penalidade de Transição SSE-AVX | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0188/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0188/REPORT.md) |
| `B-0189` — Queda de Clock em Instruções Vetoriais Largas (AVX-512 Downclocking) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0189/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0189/REPORT.md) |
| `B-0190` — Thrashing de Micro-Op Cache (DSB) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0190/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0190/REPORT.md) |
| `B-0191` — Estouro de Return Stack Buffer (RSB) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0191/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0191/REPORT.md) |
| `B-0192` — Penalidade de Ponto Flutuante Subnormal (Denormal Microcode Assist) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0192/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0192/REPORT.md) |
| `B-0193` — Machine Clear por Código Automodificável (SMC) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0193/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0193/REPORT.md) |
| `B-0194` — Penalidade de Split-Lock (Bus Lock) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0194/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0194/REPORT.md) |
| `B-0195` — Stall de Frontend por Alinhamento de Macro-Fusão (JCC Erratum) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0195/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0195/REPORT.md) |
| `B-0196` — Latência NUMA e NUMA Balancing (Page Fault Migration) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0196/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0196/REPORT.md) |
| `B-0197` — Mau Posicionamento em Escalonamento Heterogêneo (P-Core / E-Core) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0197/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0197/REPORT.md) |
| `B-0198` — Oversubscription Thrashing em Escalonadores CFS / EEVDF | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0198/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0198/REPORT.md) |
| `B-0199` — Degradação de SMT / Hyper-Threading sob Pressão de Cache L1/L2 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0199/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0199/REPORT.md) |
| `B-0200` — Throttling de Burst em Cgroups CFS | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0200/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0200/REPORT.md) |
| `B-0201` — Gargalo de Interrupção e Tempestade de Interrupções (Interrupt Storm) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0201/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0201/REPORT.md) |
| `B-0202` — Sobrecarga de Chamada de Sistema e Transição Usuário-Kernel (Syscall / Ring Transition) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0202/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0202/REPORT.md) |
| `B-0203` — Mitigações de Execução Especulativa (Spectre / Meltdown / KPTI Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0203/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0203/REPORT.md) |
| `B-0204` — Overhead de Tradução em Virtio / SR-IOV | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0204/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0204/REPORT.md) |
| `B-0205` — Overhead de Emulação de Modelo de Memória (TSO em ARM) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0205/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0205/REPORT.md) |
| `B-0206` — Latência de Saída de Estados C-State / P-State e DVFS Hysteresis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0206/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0206/REPORT.md) |
| `B-0207` — Colapso da Razão Bytes-por-FLOP em Memórias DDR5 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0207/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0207/REPORT.md) |
| `B-0208` — Conflito de Banco e Row Buffer Miss em DRAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0208/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0208/REPORT.md) |
| `B-0209` — Conflito de Canal e Sub-Canal em DDR5 / LPDDR5X | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0209/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0209/REPORT.md) |
| `B-0210` — Penalidade de Troca de Rank em DRAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0210/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0210/REPORT.md) |
| `B-0211` — Latência de Invalidação de Cache em DMA Coerente (CXL.cache Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0211/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0211/REPORT.md) |
| `B-0212` — Penalidade de Compressão de Memória em Hardware (CXL Memory Pooling Latency) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0212/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0212/REPORT.md) |
| `B-0213` — Gargalo de Interconexão (PCIe, NVLink, CXL, Bus Contention) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0213/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0213/REPORT.md) |
| `B-0214` — Gargalo de Transferência DMA PCIe Host-Device | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0214/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0214/REPORT.md) |
| `B-0215` — Overhead de Flush e Invalidação em DMA Não-Coerente | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0215/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0215/REPORT.md) |
| `B-0216` — Saturação de PCIe por Tráfego GPUDirect Peer-to-Peer | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0216/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0216/REPORT.md) |
| `B-0217` — Parede de I/O e Armazenamento (I/O Wall / Storage Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0217/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0217/REPORT.md) |
| `B-0218` — Amplificação de Escrita e Leitura (Write / Read Amplification) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0218/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0218/REPORT.md) |
| `B-0219` — Pausas de FTL Garbage Collection em SSDs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0219/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0219/REPORT.md) |
| `B-0220` — Penhasco de Exaustão de Cache SLC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0220/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0220/REPORT.md) |
| `B-0221` — Saturação de Profundidade de Fila NVMe vs Latência de Cauda | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0221/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0221/REPORT.md) |
| `B-0222` — Gargalo de Tabela L2P em SSDs DRAM-less (HMB Penalty) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0222/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0222/REPORT.md) |
| `B-0223` — Degradação por Envelhecimento de Extents em Sistemas de Arquivos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0223/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0223/REPORT.md) |
| `B-0224` — Amplificação de Journaling Duplo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0224/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0224/REPORT.md) |
| `B-0225` — Barreira de Durabilidade fsync() e Cache de Disco (FUA / FLUSH CACHE) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0225/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0225/REPORT.md) |
| `B-0226` — Anomalias de Crash Consistency por Reordenação de Escritas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0226/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0226/REPORT.md) |
| `B-0227` — Fragmentação e Amplificação de Metadados Copy-on-Write (CoW) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0227/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0227/REPORT.md) |
| `B-0228` — Degradação de Desempenho em Sistemas de Arquivos Acima de 80% de Ocupação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0228/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0228/REPORT.md) |
| `B-0229` — Penalidade Read-Modify-Write e Write Hole em RAID-5/6 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0229/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0229/REPORT.md) |
| `B-0230` — Gargalo de RAM de Tabela de Hash em Deduplicação Inline | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0230/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0230/REPORT.md) |
| `B-0231` — Degradação de Readahead sob Acesso Aleatório | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0231/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0231/REPORT.md) |
| `B-0232` — Overhead de Escalonadores de I/O (MQ-Deadline / BFQ) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0232/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0232/REPORT.md) |
| `B-0233` — Estrangulamento por Páginas Sujas (Dirty Page Writeback Stall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0233/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0233/REPORT.md) |
| `B-0234` — Amplificação de Nivelamento de Desgaste em SSDs (Wear Leveling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0234/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0234/REPORT.md) |
| `B-0235` — Restrições de Escrita Sequencial em ZNS / SMR | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0235/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0235/REPORT.md) |
| `B-0236` — Gargalo de Metadados em Sistemas de Arquivos Distribuídos (MDS Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0236/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0236/REPORT.md) |
| `B-0237` — Sobrecarga de Semântica POSIX Estrita | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0237/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0237/REPORT.md) |
| `B-0238` — Sobrecarga de Criptografia de Disco em Software (dm-crypt CPU Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0238/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0238/REPORT.md) |
| `B-0239` — Overhead de CPU em Memória Comprimida (zRAM / zswap) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0239/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0239/REPORT.md) |
| `B-0240` — Latência de Criptografia de Memória Total (SEV / TDX / AES-XTS) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0240/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0240/REPORT.md) |
| `B-0241` — Divergência de Warp / Wavefront (SIMD / SIMT Divergence) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0241/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0241/REPORT.md) |
| `B-0242` — Subutilização de Wavefronts por Grupos de Trabalho Desbalanceados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0242/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0242/REPORT.md) |
| `B-0243` — Quantização de Ondas em GPU (Wave Quantization / Tail Effect) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0243/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0243/REPORT.md) |
| `B-0244` — Conflitos de Banco de Memória Compartilhada (Bank Conflicts) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0244/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0244/REPORT.md) |
| `B-0245` — Register Spilling e Limite de Ocupação de SM (GPU Occupancy Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0245/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0245/REPORT.md) |
| `B-0246` — Penhasco de Ocupação por Pressão de LDS / Shared Memory | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0246/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0246/REPORT.md) |
| `B-0247` — Acesso Global Não-Coalescente em GPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0247/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0247/REPORT.md) |
| `B-0248` — Penalidade de Esparsidade Não-Estruturada em Tensor Cores | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0248/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0248/REPORT.md) |
| `B-0249` — Subutilização de Tensor Cores em Matrizes Pequenas ou Não-Múltiplas de 16/32 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0249/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0249/REPORT.md) |
| `B-0250` — Latência de Lançamento de Kernel em GPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0250/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0250/REPORT.md) |
| `B-0251` — Barreira de Sincronização de Grid e Coerência L2 Flush em GPU | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0251/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0251/REPORT.md) |
| `B-0252` — Saturação de Unidades de Funções Especiais em GPU (SFU Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0252/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0252/REPORT.md) |
| `B-0253` — Penalidade de Divisão e Módulo Inteiro em Shaders / Kernels GPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0253/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0253/REPORT.md) |
| `B-0254` — Contenção de Operações Atômicas Globais em GPU (Atomic Contention Cliff) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0254/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0254/REPORT.md) |
| `B-0255` — Pressão de Cache de Constantes e Texturas em GPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0255/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0255/REPORT.md) |
| `B-0256` — Thrashing de Migração de Página em Memória Unificada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0256/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0256/REPORT.md) |
| `B-0257` — Penhasco de Escalabilidade Multi-GPU (AFR / SFR) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0257/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0257/REPORT.md) |
| `B-0258` — Parede de Comunicação em Clusters (Communication Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0258/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0258/REPORT.md) |
| `B-0259` — Limites de Comunicação Coletiva (All-Reduce / All-to-All / All-Gather / Reduce-Scatter) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0259/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0259/REPORT.md) |
| `B-0260` — Congestão e Bloqueio Head-of-Line (HoL Blocking) em Switches e HTTP/2 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0260/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0260/REPORT.md) |
| `B-0261` — Incast TCP em Data Centers | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0261/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0261/REPORT.md) |
| `B-0262` — Bufferbloat | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0262/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0262/REPORT.md) |
| `B-0263` — Limite de Produto Largura de Banda-Atraso (BDP) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0263/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0263/REPORT.md) |
| `B-0264` — Limite de Throughput TCP de Mathis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0264/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0264/REPORT.md) |
| `B-0265` — Sincronização Global de Fluxos TCP | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0265/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0265/REPORT.md) |
| `B-0266` — Injustiça de RTT em Controle de Congestionamento (CUBIC / BBR) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0266/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0266/REPORT.md) |
| `B-0267` — Efeito Parking Lot em Controle de Congestionamento | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0267/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0267/REPORT.md) |
| `B-0268` — Polarização de Fluxos Elefantes em ECMP | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0268/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0268/REPORT.md) |
| `B-0269` — Descartes por Microburst em Switches de Buffer Raso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0269/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0269/REPORT.md) |
| `B-0270` — Tempestade de Pause Frames PFC e Deadlock em RoCEv2 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0270/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0270/REPORT.md) |
| `B-0271` — Queda de Vazão em RoCE sob Perda de Pacotes (Go-Back-N Penalty) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0271/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0271/REPORT.md) |
| `B-0272` — Sobrecarga de Protocolo RDMA por Exaustão de Cache de QPs na NIC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0272/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0272/REPORT.md) |
| `B-0273` — Bloqueio de Crédito de Controle de Fluxo em InfiniBand / Omni-Path | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0273/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0273/REPORT.md) |
| `B-0274` — Parede de Pacotes Por Segundo (PPS Wall em 64 Bytes) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0274/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0274/REPORT.md) |
| `B-0275` — Saturação de SoftIRQ e NAPI em 100GbE / 400GbE+ | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0275/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0275/REPORT.md) |
| `B-0276` — Sobrecarga de SKB e Coalescência de Interrupções | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0276/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0276/REPORT.md) |
| `B-0277` — Colisão de Hash em RSS de Placas de Rede | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0277/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0277/REPORT.md) |
| `B-0278` — Reordenação de Pacotes em Links Multipath | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0278/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0278/REPORT.md) |
| `B-0279` — Gargalo de CPU por Criptografia por Pacote em QUIC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0279/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0279/REPORT.md) |
| `B-0280` — Overhead de Handshake TLS / Slow Start em Conexões Curtas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0280/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0280/REPORT.md) |
| `B-0281` — Redução de MTU por Encapsulamento e Fragmentação IP | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0281/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0281/REPORT.md) |
| `B-0282` — Esgotamento de Cache DNS | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0282/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0282/REPORT.md) |
| `B-0283` — Saturação de Tabelas NAT / Conntrack / ARP / NDP | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0283/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0283/REPORT.md) |
| `B-0284` — Oscilação e Convergência Lenta de BGP | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0284/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0284/REPORT.md) |
| `B-0285` — Assimetria de Caminho em Sincronização PTP / NTP | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0285/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0285/REPORT.md) |
| `B-0286` — Exaustão de Pool de Conexões e Portas Efêmeras (TIME_WAIT) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0286/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0286/REPORT.md) |
| `B-0287` — Sobrecarga de Criptografia de Transporte em Proxies L7 / Service Mesh | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0287/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0287/REPORT.md) |
| `B-0288` — Amplificação de Latência em Microsserviços (Fan-Out Tail Latency) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0288/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0288/REPORT.md) |
| `B-0289` — Amplificação de Latência de Cauda (Tail Latency / P99 Amplification) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0289/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0289/REPORT.md) |
| `B-0290` — Efeito Retardatário (Straggler Effect) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0290/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0290/REPORT.md) |
| `B-0291` — Problema da Metástase de Falhas (Metastable Failures) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0291/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0291/REPORT.md) |
| `B-0292` — Degradação por Dependência Transitiva (Cascading Failure) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0292/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0292/REPORT.md) |
| `B-0293` — Efeito Rebanho Trovejante (Thundering Herd) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0293/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0293/REPORT.md) |
| `B-0294` — Invalidação em Cascata de Cache Distribuído (Cache Stampede) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0294/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0294/REPORT.md) |
| `B-0295` — Tempestade de Retentativas (Retry Storm) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0295/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0295/REPORT.md) |
| `B-0296` — Cascata de Backpressure em Streaming de Eventos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0296/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0296/REPORT.md) |
| `B-0297` — Expiração de Lease por Pausa de GC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0297/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0297/REPORT.md) |
| `B-0298` — Anomalia de Split-Brain | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0298/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0298/REPORT.md) |
| `B-0299` — Gargalo de Líder em Consenso Raft / Paxos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0299/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0299/REPORT.md) |
| `B-0300` — Livelock de Eleição por Voto Dividido (Split Vote) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0300/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0300/REPORT.md) |
| `B-0301` — Bloqueio do Commit em Duas Fases (2PC) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0301/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0301/REPORT.md) |
| `B-0302` — Pontos Quentes em Particionamento (Hot Key / Partition Skew) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0302/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0302/REPORT.md) |
| `B-0303` — Tempestade de Rebalanceamento de Shards | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0303/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0303/REPORT.md) |
| `B-0304` — Amplificação de Log de Replicação em Escritas Intensivas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0304/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0304/REPORT.md) |
| `B-0305` — Contenção de Contadores Monotônicos Distribuídos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0305/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0305/REPORT.md) |
| `B-0306` — Tombstone Bloat e Limite de Tamanho de Estado em CRDTs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0306/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0306/REPORT.md) |
| `B-0307` — Teorema RUM (Read, Update, Memory Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0307/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0307/REPORT.md) |
| `B-0308` — Teorema PDQ (Performance, Durability, Queryability) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0308/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0308/REPORT.md) |
| `B-0309` — Amplificação de Espaço e Write Stall em Árvores LSM e B-Trees | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0309/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0309/REPORT.md) |
| `B-0310` — Degradação de Índices B-Tree sob Chaves Aleatórias (UUIDv4 Page Splits) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0310/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0310/REPORT.md) |
| `B-0311` — Amplificação de Leitura em Tabelas Colunares (OLTP vs OLAP Tradeoff) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0311/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0311/REPORT.md) |
| `B-0312` — Amplificação de Leitura em Índices Secundários Globais | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0312/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0312/REPORT.md) |
| `B-0313` — Contenção de Write-Ahead Log (WAL Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0313/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0313/REPORT.md) |
| `B-0314` — Anomalias de Isolamento de Transações (Write Skew / Phantom Read / Snapshot Isolation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0314/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0314/REPORT.md) |
| `B-0315` — Bloat de Tuplas Mortas e Autovacuum Stall em MVCC | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0315/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0315/REPORT.md) |
| `B-0316` — Latência de Recuperação de Crash em Checkpoints Grandes | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0316/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0316/REPORT.md) |
| `B-0317` — Flutuação de Plano de Consulta (Plan Flip / Parameter Sniffing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0317/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0317/REPORT.md) |
| `B-0318` — Problema de Otimização de Junção em Bancos de Dados (Join Ordering) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0318/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0318/REPORT.md) |
| `B-0319` — Maldição da Cardinalidade em Estimativa de Consultas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0319/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0319/REPORT.md) |
| `B-0320` — Problema do Frio de Cache (Cold Start / Cache Warming) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0320/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0320/REPORT.md) |
| `B-0321` — Degradação de Bloom Filters sob Exclusões (Counting Bloom Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0321/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0321/REPORT.md) |
| `B-0322` — Custo de Serialização/Desserialização (SerDe Tax / Data Center Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0322/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0322/REPORT.md) |
| `B-0323` — Parede de Parsing Textual (JSON / XML) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0323/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0323/REPORT.md) |
| `B-0324` — Sobrecarga de Cópia Zero vs Cópias de Buffer Kernel-Espaço de Usuário | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0324/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0324/REPORT.md) |
| `B-0325` — Saturação de CPU por Compressão em RPCs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0325/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0325/REPORT.md) |
| `B-0326` — Imposto de Observabilidade (Telemetria e Tracing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0326/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0326/REPORT.md) |
| `B-0327` — Parede de Evolução de Esquema e Compatibilidade Retroativa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0327/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0327/REPORT.md) |
| `B-0328` — Limite de Resolução de Temporizadores do SO (Timer Jitter / Tick Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0328/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0328/REPORT.md) |
| `B-0329` — Sobrecarga de Alocação Dinâmica (Heap Contention / Malloc / Fragmentação de Arena) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0329/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0329/REPORT.md) |
| `B-0330` — Acúmulo de Memória em Período de Graça RCU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0330/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0330/REPORT.md) |
| `B-0331` — Sobrecarga de struct page por Terabyte de RAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0331/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0331/REPORT.md) |
| `B-0332` — Cache Line Bouncing em Contagem de Referências Atômica (Arc / shared_ptr) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0332/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0332/REPORT.md) |
| `B-0333` — Saturação de Pool de Threads e Esgotamento de Descritores (ulimit) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0333/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0333/REPORT.md) |
| `B-0334` — Efeito Vizinho Barulhento (LLC Contention) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0334/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0334/REPORT.md) |
| `B-0335` — Anomalia de Belady | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0335/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0335/REPORT.md) |
| `B-0336` — Exaustão de Entropia do Kernel | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0336/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0336/REPORT.md) |
| `B-0337` — Desperdício de Alinhamento e Padding de Structs (AoS vs SoA Memory Layout Tax) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0337/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0337/REPORT.md) |
| `B-0338` — Perda de Localidade Espacial e Temporal (Pointer Chasing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0338/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0338/REPORT.md) |
| `B-0339` — Bloat de Ponteiros de 64 Bits | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0339/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0339/REPORT.md) |
| `B-0340` — Indireção de Heap vs Estouro de Pilha | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0340/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0340/REPORT.md) |
| `B-0341` — Limite de Memória de Pilha em Recursão Profunda sem Tail-Call Optimization | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0341/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0341/REPORT.md) |
| `B-0342` — Limite de Vetorização Automática (Loop-Carried Dependencies e Aliasing) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0342/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0342/REPORT.md) |
| `B-0343` — Penalidade de Gather/Scatter, Mascaramento e Reduções Horizontais SIMD | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0343/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0343/REPORT.md) |
| `B-0344` — Limite do Modelo Poliedral em Loops Não-Afins | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0344/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0344/REPORT.md) |
| `B-0345` — Limite de Inlining vs Explosão de Código (Code Bloat / I-Cache Pollution) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0345/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0345/REPORT.md) |
| `B-0346` — Explosão de Tamanho de Grafo de Fluxo de Controle em Loop Unrolling | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0346/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0346/REPORT.md) |
| `B-0347` — Alocação de Registradores, Agendamento e Seleção de Instruções em Compiladores | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0347/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0347/REPORT.md) |
| `B-0348` — Complexidade de Superotimização de Código | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0348/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0348/REPORT.md) |
| `B-0349` — Barreira de Auto-Paralelização sob Efeitos Colaterais | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0349/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0349/REPORT.md) |
| `B-0350` — Explosão Exponencial de Análise Interprocedural em Compiladores | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0350/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0350/REPORT.md) |
| `B-0351` — Tradeoff Precisão-Escalabilidade em Análise de Ponteiros (Andersen / Steensgaard) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0351/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0351/REPORT.md) |
| `B-0352` — Falha de Desambiguação de Memória em Compilação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0352/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0352/REPORT.md) |
| `B-0353` — Deriva de Distribuição em Otimização Guiada por Perfil (PGO) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0353/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0353/REPORT.md) |
| `B-0354` — Parede de Memória de Link-Time Optimization (LTO) e Linkers | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0354/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0354/REPORT.md) |
| `B-0355` — Explosão de Tempo de Compilação de Templates e Borrow Checking | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0355/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0355/REPORT.md) |
| `B-0356` — Explosão de Binário por Monomorfização de Genéricos | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0356/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0356/REPORT.md) |
| `B-0357` — Barreira de Determinismo em Compilação Paralela e Reprodutível | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0357/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0357/REPORT.md) |
| `B-0358` — Perda de Otimizações em Fronteiras ABI / FFI | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0358/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0358/REPORT.md) |
| `B-0505` — Maldição da Dimensionalidade (em dados reais com variedade intrínseca de baixa dimensão) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0505/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0505/REPORT.md) |
| `B-0506` — Dilema Viés-Variância (Bias-Variance Tradeoff) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0506/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0506/REPORT.md) |
| `B-0507` — Descida Dupla (Double Descent) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0507/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0507/REPORT.md) |
| `B-0508` — Fenômeno de Grokking | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0508/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0508/REPORT.md) |
| `B-0509` — Colapso Neural (Neural Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0509/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0509/REPORT.md) |
| `B-0510` — Gargalo de Informação (Information Bottleneck) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0510/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0510/REPORT.md) |
| `B-0511` — Colapso de Modelo (Model Collapse) / Maldição da Recursão / Habsburg AI | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0511/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0511/REPORT.md) |
| `B-0512` — Colapso de Generalização sob Contaminação de Dados Sintéticos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0512/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0512/REPORT.md) |
| `B-0513` — Leis de Escala Empíricas (Chinchilla / Kaplan / Hestness / Henighan / Bahri / Sharma-Kaplan / Maloney / Bordelon / Kumar / Dettmers-Zettlemoyer / Snell / Clark-Ludziejewski MoE / Sardana-Frankle / Dohmatob / Broken Neural Scaling Laws / Epoch Degradation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0513/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0513/REPORT.md) |
| `B-0514` — Catastrophic Forgetting (Esquecimento Catastrófico) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0514/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0514/REPORT.md) |
| `B-0515` — Dilema Estabilidade-Plasticidade e Interferência Retroativa/Proativa | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0515/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0515/REPORT.md) |
| `B-0516` — Perda de Plasticidade Contínua (Primacy Bias / Dormant Neurons / Shrink-and-Perturb) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0516/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0516/REPORT.md) |
| `B-0517` — Dilema Transferência Para Frente vs Transferência Reversa | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0517/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0517/REPORT.md) |
| `B-0518` — Deriva de Representação em Replay de Memória Finita | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0518/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0518/REPORT.md) |
| `B-0519` — Quebra de Aproximação da Matriz de Fisher em EWC / SI | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0519/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0519/REPORT.md) |
| `B-0520` — Parede de Crescimento de Parâmetros em Redes Dinâmicas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0520/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0520/REPORT.md) |
| `B-0521` — Complexidade Quadrática da Autoatenção (O(N^2)) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0521/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0521/REPORT.md) |
| `B-0522` — Gargalo de KV Cache (KV Cache Memory Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0522/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0522/REPORT.md) |
| `B-0523` — Penhasco de Evicção em Compressão de KV Cache (H2O / Scissorhands) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0523/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0523/REPORT.md) |
| `B-0524` — Fragmentação de Blocos em PagedAttention | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0524/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0524/REPORT.md) |
| `B-0525` — Parede Prefill vs Decode em KV Cache Offloading | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0525/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0525/REPORT.md) |
| `B-0526` — Barreira de Recomputação de Prefill em Contexto Infinito Sem Cache Persistente | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0526/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0526/REPORT.md) |
| `B-0527` — Colisão de Chaves na Quantização de KV Cache e Distorção de Outliers INT2/INT4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0527/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0527/REPORT.md) |
| `B-0528` — Incompatibilidade de FlashAttention com Esparsidade Dinâmica Arbitrária | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0528/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0528/REPORT.md) |
| `B-0529` — Acúmulo de Erro Numérico em FlashAttention FP8 / INT8 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0529/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0529/REPORT.md) |
| `B-0530` — Limite Inferior de Atenção Esparsa em Acesso Aleatório | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0530/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0530/REPORT.md) |
| `B-0531` — Razão Comunicação-Computação em Ring Attention | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0531/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0531/REPORT.md) |
| `B-0532` — Desequilíbrio de Carga de Máscara Causal em Context Parallelism | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0532/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0532/REPORT.md) |
| `B-0533` — Lost in the Middle (Perda no Meio do Contexto) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0533/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0533/REPORT.md) |
| `B-0534` — Dispersão / Colapso de Entropia de Atenção (Attention Entropy Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0534/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0534/REPORT.md) |
| `B-0535` — Sumidouros de Atenção (Attention Sinks) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0535/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0535/REPORT.md) |
| `B-0536` — Problema do Polítopo de Atenção e Diluição 1/N em Softmax | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0536/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0536/REPORT.md) |
| `B-0537` — Congelamento de Entropia de Atenção por Escala de Temperatura | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0537/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0537/REPORT.md) |
| `B-0538` — Explosão de Logits QK e Underflow de Softmax em Contexto Extremo | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0538/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0538/REPORT.md) |
| `B-0539` — Redundância de Cabeças de Atenção (Head Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0539/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0539/REPORT.md) |
| `B-0540` — Degeneração de Atenção por Saturação de Norma de Chaves e Consultas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0540/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0540/REPORT.md) |
| `B-0541` — Erro de Arredondamento em Atenção com Mantissa Inferior a log N Bits | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0541/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0541/REPORT.md) |
| `B-0542` — Gargalo de Softmax (Softmax Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0542/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0542/REPORT.md) |
| `B-0543` — Falha de Generalização de Comprimento (Length Extrapolation Failure) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0543/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0543/REPORT.md) |
| `B-0544` — Extrapolação de Frequência em RoPE (NTK / YaRN / theta-Ceiling / Interpolação Linear / Oscilações) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0544/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0544/REPORT.md) |
| `B-0545` — Saturação de Extrapolação de Viés Posicional (ALiBi / T5 Bias) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0545/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0545/REPORT.md) |
| `B-0546` — Perda de Sensibilidade Posicional Absoluta em NoPE | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0546/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0546/REPORT.md) |
| `B-0547` — Dependência Estrutural de Tokens Delimitadores e BOS | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0547/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0547/REPORT.md) |
| `B-0548` — Colapso de Variância em MQA / GQA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0548/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0548/REPORT.md) |
| `B-0549` — Gargalo de Compressão Latente em MLA (Multi-Head Latent Attention Rank Limit) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0549/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0549/REPORT.md) |
| `B-0550` — Piso de Aproximação em Atenção de Baixo Posto (Linformer / Performer Floor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0550/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0550/REPORT.md) |
| `B-0551` — Cegueira de Horizonte em Atenção de Janela Deslizante | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0551/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0551/REPORT.md) |
| `B-0552` — Perda de Granularidade Fina em Pooling Hierárquico de Tokens | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0552/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0552/REPORT.md) |
| `B-0553` — Limite de Memória de Estado Fixo (Recurrent / SSM State Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0553/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0553/REPORT.md) |
| `B-0554` — Colisão de Capacidade de Estado em SSMs (Mamba / RWKV / RetNet) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0554/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0554/REPORT.md) |
| `B-0555` — Barreira de Recuperação Associativa Multi-Consulta (MQAR) em SSMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0555/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0555/REPORT.md) |
| `B-0556` — Limite de Retenção de Estado em HiPPO / S4 / S5 | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0556/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0556/REPORT.md) |
| `B-0557` — Limite de Memória Associativa em Atenção Linear (DeltaNet / Fast Weight Programmers) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0557/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0557/REPORT.md) |
| `B-0558` — Teto de Capacidade de Estado Recorrente Matricial (O(d^2) State Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0558/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0558/REPORT.md) |
| `B-0559` — Limite de Horizonte Efetivo em Modelos Híbridos Atenção-SSM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0559/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0559/REPORT.md) |
| `B-0560` — Barreira de Paralelismo Temporal em RNNs Não-Lineares (O(T)) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0560/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0560/REPORT.md) |
| `B-0561` — Saturação de Slots em Neural Turing Machines / DNC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0561/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0561/REPORT.md) |
| `B-0562` — Interferência de Endereçamento por Conteúdo em Memórias Diferenciáveis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0562/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0562/REPORT.md) |
| `B-0563` — Capacidade de Memória Associativa de Hopfield (0,138N) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0563/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0563/REPORT.md) |
| `B-0564` — Teto de Recall Exact-Match em Memória Vetorial (RAG Recall Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0564/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0564/REPORT.md) |
| `B-0565` — Limite de Posto de Produto Interno em Recuperação Densa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0565/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0565/REPORT.md) |
| `B-0566` — Maldição de Hubness em Alta Dimensão e Efeito de Comprimento em Cosseno | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0566/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0566/REPORT.md) |
| `B-0567` — Degradação de Precisão em Chunking de Documentos (Boundary Context Loss) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0567/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0567/REPORT.md) |
| `B-0568` — Desalinhamento Lexical vs Dense em Recuperação Híbrida | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0568/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0568/REPORT.md) |
| `B-0569` — Barreira de Raciocínio Multi-Documento (Lost Across Documents) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0569/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0569/REPORT.md) |
| `B-0570` — Deriva de Espaço Latente e Stale Key Drift em Memórias Vetoriais Externas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0570/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0570/REPORT.md) |
| `B-0571` — Barreira de Atualização Atômica em Índices HNSW / IVF-PQ | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0571/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0571/REPORT.md) |
| `B-0572` — Erro de Quantização por Produto (PQ / OPQ Recall Ceiling) e Fronteira Recall-Latência ANN | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0572/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0572/REPORT.md) |
| `B-0573` — Perda em Cascata por Sumarização Recursiva de Histórico | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0573/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0573/REPORT.md) |
| `B-0574` — Limite de Fidelidade de Compressão de Contexto (ICAE / AutoCompressor / Soft Prompts / Gist Tokens) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0574/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0574/REPORT.md) |
| `B-0575` — Penhasco Sintático em Compressão de Prompts por Perplexidade (LLMLingua Cliff) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0575/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0575/REPORT.md) |
| `B-0576` — Desvanecimento de Sinais em Cross-Attention de Memória Externa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0576/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0576/REPORT.md) |
| `B-0577` — Degradação Multi-Agulha em Contexto Longo (RULER / NoLiMa) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0577/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0577/REPORT.md) |
| `B-0578` — Sensibilidade a Distratores Contextuais (GSM-IC) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0578/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0578/REPORT.md) |
| `B-0579` — Conflito entre Conhecimento Paramétrico e Contextual | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0579/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0579/REPORT.md) |
| `B-0580` — Apodrecimento de Contexto Multi-Turno (Context Rot) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0580/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0580/REPORT.md) |
| `B-0581` — Decaimento de Rastreamento de Entidades em Narrativas Extensas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0581/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0581/REPORT.md) |
| `B-0582` — Decaimento de Instruções de Sistema em Diálogos Multi-Turno (System Prompt Drift) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0582/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0582/REPORT.md) |
| `B-0583` — Cascata de Autocondicionamento por Erros Próprios no Histórico | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0583/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0583/REPORT.md) |
| `B-0584` — Barreira de Resolução de Referência Anafórica em Documentos de Milhões de Tokens | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0584/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0584/REPORT.md) |
| `B-0585` — Diluição de Gradiente em Contexto Longo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0585/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0585/REPORT.md) |
| `B-0586` — Limite de Expressividade TC^0 / FO(M) em Transformers de Profundidade Fixa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0586/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0586/REPORT.md) |
| `B-0587` — Barreira de Profundidade Fixa sem Chain-of-Thought | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0587/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0587/REPORT.md) |
| `B-0588` — Barreira de Composição Multi-Salto (k-Hop) em Transformers | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0588/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0588/REPORT.md) |
| `B-0589` — Barreira de Contagem Modular, Paridade, Dyck-k e Grupos Não-Solúveis (A5) em Transformers | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0589/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0589/REPORT.md) |
| `B-0590` — Barreira de Linguagens Regulares Não-Aperiódicas, Sensíveis ao Contexto e Alcance em Grafos sem CoT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0590/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0590/REPORT.md) |
| `B-0591` — Outliers de Ativação e Fenômeno de Ativações Massivas em LLMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0591/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0591/REPORT.md) |
| `B-0592` — Super-Weights em LLMs (Fragilidade de Pesos Únicos) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0592/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0592/REPORT.md) |
| `B-0593` — Degradação de Cauda e Quantization Reasoning Cliff | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0593/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0593/REPORT.md) |
| `B-0594` — Degradação Pós-Quantização por Overtraining | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0594/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0594/REPORT.md) |
| `B-0595` — Teto de Sensibilidade da Hessiana em Quantização (OBQ / GPTQ / AWQ) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0595/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0595/REPORT.md) |
| `B-0596` — Barreira de Capacidade de 1 Bit (BitNet), 1,58 Bit (Ternária), 2 Bits e 3,6 Bits por Parâmetro | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0596/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0596/REPORT.md) |
| `B-0597` — Erro de Clamping de Cauda em Quantização Simétrica Uniforme | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0597/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0597/REPORT.md) |
| `B-0598` — Viés de Calibração de Dados em Quantização Pós-Treino (PTQ Overfitting) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0598/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0598/REPORT.md) |
| `B-0599` — Divergência de Treino em QAT Sub-4-Bit (Gradient Oscillation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0599/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0599/REPORT.md) |
| `B-0600` — Sombreamento de Outliers em Microscaling (MXFP4 / MXFP6 Block Shadowing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0600/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0600/REPORT.md) |
| `B-0601` — Barreira de Escala de Codebook em Quantização Vetorial Sub-1-Bit | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0601/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0601/REPORT.md) |
| `B-0602` — Teto de Quantização de Reticulados (E8 / Leech — QuIP# / QTIP Floor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0602/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0602/REPORT.md) |
| `B-0603` — Fragilidade de Embeddings e LM-Head sob Quantização Extrema | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0603/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0603/REPORT.md) |
| `B-0604` — Piso de Aproximação em Redes Sem Multiplicação (AdderNet / ShiftAddNet) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0604/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0604/REPORT.md) |
| `B-0605` — Perda de Precisão em Pesos Comprimidos por Matrizes Estruturadas (Monarch / Butterfly / Kronecker) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0605/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0605/REPORT.md) |
| `B-0606` — Perda de Cauda Espectral em Fatoração SVD / Nyström e Espectro de Posto Cheio em MLPs | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0606/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0606/REPORT.md) |
| `B-0607` — Incompressibilidade de Mantissas de Pesos Treinados (Piso Entrópico de Zip de Pesos) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0607/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0607/REPORT.md) |
| `B-0608` — Teto de Capacidade em Compartilhamento de Pesos (Weight Tying) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0608/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0608/REPORT.md) |
| `B-0609` — Limite de Esparsidade de Poda (Lottery Ticket / Layer Collapse / Depth e Width Pruning / Recuperação Pós-Poda) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0609/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0609/REPORT.md) |
| `B-0610` — Sobrecarga de Índices CSR/CSC em Esparsidade Não-Estruturada e Restrição 2:4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0610/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0610/REPORT.md) |
| `B-0611` — Gargalo de Posto em LoRA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0611/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0611/REPORT.md) |
| `B-0612` — Colapso de Roteamento e Load Imbalance em Mixture-of-Experts (MoE) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0612/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0612/REPORT.md) |
| `B-0613` — Instabilidade de Router Flip em MoE Quantizado | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0613/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0613/REPORT.md) |
| `B-0614` — Custo de Comunicação All-to-All em MoE Esparso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0614/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0614/REPORT.md) |
| `B-0615` — Descarte de Tokens em MoE (Token Dropping / Capacity Factor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0615/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0615/REPORT.md) |
| `B-0616` — Arrependimento de Roteamento Top-1 / Top-2 em MoE Esparso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0616/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0616/REPORT.md) |
| `B-0617` — Parede de Memória de Parâmetros Totais vs Ativos em MoE | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0617/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0617/REPORT.md) |
| `B-0618` — Interferência Pós-Fusão em Especialistas MoE e Falha OOD em Roteadores | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0618/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0618/REPORT.md) |
| `B-0619` — Desvanecimento e Explosão de Gradiente e Platôs Estéreis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0619/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0619/REPORT.md) |
| `B-0620` — Colapso de Posto (Rank Collapse) e Colapso de Representação (Dimensional Collapse) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0620/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0620/REPORT.md) |
| `B-0621` — Degeneração de Representação (Anisotropia / Cone Effect em Embeddings) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0621/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0621/REPORT.md) |
| `B-0622` — Quebra de Isometria Dinâmica em Redes Profundas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0622/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0622/REPORT.md) |
| `B-0623` — Deriva de Estatísticas de Batch Normalization e Saturação de LayerNorm | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0623/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0623/REPORT.md) |
| `B-0624` — Crescimento de Variância Pre-LN e Instabilidade de Gradiente Post-LN | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0624/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0624/REPORT.md) |
| `B-0625` — Viés Espectral (Frequency Principle) e Regime Lazy / Barreira NTK | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0625/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0625/REPORT.md) |
| `B-0626` — Colapso de Propagação de Sinal na Inicialização | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0626/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0626/REPORT.md) |
| `B-0627` — Fenômeno Slingshot e Mecanismo de Catapulta | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0627/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0627/REPORT.md) |
| `B-0628` — Viés de Simplicidade Extrema e Fenômeno de Dying ReLU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0628/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0628/REPORT.md) |
| `B-0629` — Fome de Gradiente (Gradient Starvation), Co-Adaptação e Shattered Gradients | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0629/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0629/REPORT.md) |
| `B-0630` — Instabilidade de Treinamento em Escala (Loss Spikes / Z-Loss) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0630/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0630/REPORT.md) |
| `B-0631` — Limite de Estabilidade de Taxa de Aprendizado (Edge of Stability) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0631/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0631/REPORT.md) |
| `B-0632` — Estagnação de Gradiente em BFloat16 e Erro de Arredondamento FP4/FP8/INT4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0632/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0632/REPORT.md) |
| `B-0633` — Overflow/Underflow de LogSumExp em Softmax Finito | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0633/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0633/REPORT.md) |
| `B-0634` — Paisagem Não-Convexa, Mínimos Locais, Pontos de Sela e Mal-Condicionamento da Hessiana | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0634/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0634/REPORT.md) |
| `B-0635` — Parede O(P^2)/O(P^3) de Otimização de Segunda Ordem e Instabilidade K-FAC / Shampoo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0635/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0635/REPORT.md) |
| `B-0636` — Escalamento Dimensional O(d) em Otimização Zeroth-Order | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0636/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0636/REPORT.md) |
| `B-0637` — Explosão Combinatória de Busca de Hiperparâmetros | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0637/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0637/REPORT.md) |
| `B-0638` — Lacuna de Otimização SGD vs Adam sob Ruído de Cauda Pesada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0638/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0638/REPORT.md) |
| `B-0639` — Limite de Paralelização de Batch Grande (Critical Batch Size) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0639/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0639/REPORT.md) |
| `B-0640` — Stale Gradients em Treino Distribuído Assíncrono | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0640/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0640/REPORT.md) |
| `B-0641` — Barreira de Sincronização de Pipeline Parallelism (Pipeline Bubble) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0641/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0641/REPORT.md) |
| `B-0642` — Activation Checkpointing Compute-Memory Tradeoff | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0642/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0642/REPORT.md) |
| `B-0643` — Gargalo de Comunicação em ZeRO / FSDP e All-Reduce em Tensor Parallelism | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0643/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0643/REPORT.md) |
| `B-0644` — Bolha de Memória de Estados do Otimizador (AdamW 12–16 B/Parâmetro) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0644/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0644/REPORT.md) |
| `B-0645` — Piso de Ruído em Otimizadores de Baixo Posto (GaLore / Adafactor) e Variância QSGD | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0645/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0645/REPORT.md) |
| `B-0646` — Client Drift em Aprendizado Federado Heterogêneo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0646/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0646/REPORT.md) |
| `B-0647` — Barreira de Decodificação Autoregressiva (Memory-Bandwidth Bound Generation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0647/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0647/REPORT.md) |
| `B-0648` — Limite de Aceitação em Decodificação Especulativa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0648/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0648/REPORT.md) |
| `B-0649` — Viés de Exposição e Autoregressive Drift | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0649/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0649/REPORT.md) |
| `B-0650` — Viés de Degeneração em Amostragem (Top-p Repetition vs Incoherence) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0650/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0650/REPORT.md) |
| `B-0651` — Problema da Inversão de Probabilidade em LLMs (Likelihood Trap) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0651/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0651/REPORT.md) |
| `B-0652` — Overconfidence / Miscalibration em Redes Profundas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0652/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0652/REPORT.md) |
| `B-0653` — Problema da Multimodalidade em Geração Paralela Não-Autoregressiva | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0653/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0653/REPORT.md) |
| `B-0654` — Barreira de Coerência em Modelos de Linguagem por Difusão Discreta | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0654/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0654/REPORT.md) |
| `B-0655` — Saturação de Destilação de Conhecimento (Capacity Gap / Perda de Emergência / Estilo vs Raciocínio) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0655/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0655/REPORT.md) |
| `B-0656` — Assimetria Forward KL vs Reverse KL em Destilação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0656/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0656/REPORT.md) |
| `B-0657` — Glitches de Tokenização BPE e Imposto de Tokenização em Idiomas de Baixo Recurso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0657/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0657/REPORT.md) |
| `B-0658` — Maldição da Reversão (Reversal Curse) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0658/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0658/REPORT.md) |
| `B-0659` — Aprendizado de Atalhos (Shortcut Learning / Efeito Clever Hans) e Subespecificação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0659/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0659/REPORT.md) |
| `B-0660` — Desvio de Distribuição / Covariável / Conceitual | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0660/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0660/REPORT.md) |
| `B-0661` — Limite de Generalização Composicional (SCAN) e Sistemática (CFQ) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0661/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0661/REPORT.md) |
| `B-0662` — Lacuna de Generalização Fluida e Abstração (ARC-AGI) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0662/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0662/REPORT.md) |
| `B-0663` — Fragilidade Simbólica sob Perturbações Irrelevantes (GSM-Symbolic) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0663/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0663/REPORT.md) |
| `B-0664` — Falha de Extrapolação em Aritmética de N Dígitos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0664/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0664/REPORT.md) |
| `B-0665` — Barreira de Planejamento Clássico em LLMs (PlanBench) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0665/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0665/REPORT.md) |
| `B-0666` — Falha de Invariância Lógica e Belief Bias em LLMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0666/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0666/REPORT.md) |
| `B-0667` — Lacuna de Autoformalização (Informal vs Provadores Formais) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0667/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0667/REPORT.md) |
| `B-0668` — Lacuna Gerador-Verificador e Limite de Autocorreção Intrínseca | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0668/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0668/REPORT.md) |
| `B-0669` — Chain-of-Thought Infiel e Overthinking em Modelos de Raciocínio | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0669/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0669/REPORT.md) |
| `B-0670` — Quebra de Coerência em Cadeias Longas de Planejamento (Error Snowballing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0670/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0670/REPORT.md) |
| `B-0671` — Ciclos de Auto-Depuração Agêntica (Doom Loops) e Fixation | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0671/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0671/REPORT.md) |
| `B-0672` — Falha de Gerenciamento de Estado em Long-Horizon Tool Use | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0672/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0672/REPORT.md) |
| `B-0673` — Alucinação de Esquemas em Tool Use e Slopsquatting | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0673/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0673/REPORT.md) |
| `B-0674` — Distração em Seleção de Ferramentas com Grandes Catálogos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0674/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0674/REPORT.md) |
| `B-0675` — Decaimento por Densidade de Instruções Simultâneas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0675/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0675/REPORT.md) |
| `B-0676` — Amplificação Composta de Erros em Sistemas Multiagente (p^n) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0676/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0676/REPORT.md) |
| `B-0677` — Deriva de Grounding em Interfaces Gráficas (GUI Grounding Drift) e Latência Computer-Use | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0677/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0677/REPORT.md) |
| `B-0678` — Injeção Direta e Indireta de Prompt e Conflito System vs User | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0678/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0678/REPORT.md) |
| `B-0679` — Sufixos Adversariais Universais e Transferência de Jailbreak | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0679/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0679/REPORT.md) |
| `B-0680` — Exemplos Esponja (Sponge Examples) e Envenenamento de Dados / LoRA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0680/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0680/REPORT.md) |
| `B-0681` — Bajulação por RLHF (Sycophancy) e Lei de Goodhart (Reward Hacking) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0681/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0681/REPORT.md) |
| `B-0682` — Viés de Verbosidade em Modelos de Recompensa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0682/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0682/REPORT.md) |
| `B-0683` — Colapso de Diversidade Mode-Seeking em DPO/RLHF e Mode Narrowing | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0683/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0683/REPORT.md) |
| `B-0684` — Colapso de Entropia de Política em GRPO / PPO | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0684/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0684/REPORT.md) |
| `B-0685` — Esquecimento de Alinhamento (Alignment Tax) e Alinhamento Superficial | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0685/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0685/REPORT.md) |
| `B-0686` — Lacuna de Generalização Fraco-para-Forte (Weak-to-Strong Gap) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0686/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0686/REPORT.md) |
| `B-0687` — Efeito Cascata e Colapso em Edição de Conhecimento (ROME / MEMIT) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0687/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0687/REPORT.md) |
| `B-0688` — Interferência de Subespaços em Abliteration Multi-Direção (Capability Bleed) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0688/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0688/REPORT.md) |
| `B-0689` — Contaminação e Saturação de Benchmarks | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0689/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0689/REPORT.md) |
| `B-0690` — Viés Posicional e de Ordem em ICL e LLM-as-a-Judge | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0690/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0690/REPORT.md) |
| `B-0691` — Ilusão de Aprendizado de Rótulos em ICL | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0691/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0691/REPORT.md) |
| `B-0692` — Sensibilidade Caótica à Formatação de Prompts | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0692/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0692/REPORT.md) |
| `B-0693` — Vulnerabilidade a Exemplos Adversariais e Overfitting Robusto | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0693/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0693/REPORT.md) |
| `B-0694` — Memorização Verbatim Não-Intencional e Extração de Dados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0694/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0694/REPORT.md) |
| `B-0695` — Dilema Precisão-Interpretabilidade, Superposição e Polissemânticidade | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0695/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0695/REPORT.md) |
| `B-0696` — Matéria Escura, Divisão e Absorção de Características em SAEs e Efeito Hidra | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0696/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0696/REPORT.md) |
| `B-0697` — Super-suavização, Super-compressão, Heterofilia, Contagem de Ciclos, 1-WL, Subgrafos, Curvatura de Ricci e Rewiring em GNNs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0697/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0697/REPORT.md) |
| `B-0698` — Gargalo Latente em DeepSets | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0698/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0698/REPORT.md) |
| `B-0699` — Modality Gap, Modality Laziness e Interferência de Gradientes Multimodal | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0699/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0699/REPORT.md) |
| `B-0700` — Explosão de Normas em Atenção Cruzada Multimodal | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0700/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0700/REPORT.md) |
| `B-0701` — Alucinação por Prior Linguístico em VLMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0701/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0701/REPORT.md) |
| `B-0702` — Teto de Resolução por Patchificação e Register Tokens em ViTs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0702/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0702/REPORT.md) |
| `B-0703` — Degradação de Leitura de Texto Denso em VLMs (OCR Resolution Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0703/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0703/REPORT.md) |
| `B-0704` — Falha de Raciocínio Espacial 3D (BlindTest) e Barreira de Contagem Visual (Subitizing Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0704/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0704/REPORT.md) |
| `B-0705` — Viés de Textura sobre Forma em CNNs e Quebra de Invariância à Translação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0705/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0705/REPORT.md) |
| `B-0706` — Inconsistência Trans-Modal em Modelos Unificados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0706/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0706/REPORT.md) |
| `B-0707` — Alucinação Física, Deriva Temporal e Quebra de Permanência de Objetos em Vídeo Longo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0707/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0707/REPORT.md) |
| `B-0708` — Problema de Janus em Geração 3D Multi-Vista | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0708/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0708/REPORT.md) |
| `B-0709` — Aliasing e Parede de Memória em NeRF e 3D Gaussian Splatting | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0709/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0709/REPORT.md) |
| `B-0710` — Tradeoff Bitrate-Fidelidade em Tokenizadores RVQ de Áudio e Vídeo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0710/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0710/REPORT.md) |
| `B-0711` — Parede de Taxa de Quadros em Tokenizadores Neurais de Áudio e Perda de Prosódia | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0711/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0711/REPORT.md) |
| `B-0712` — Deriva de Timbre em Síntese de Voz Longa e Loops em Silêncio em ASR | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0712/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0712/REPORT.md) |
| `B-0713` — Colapso Posterior em VAEs e Colapso de Codebook em VQ-VAE | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0713/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0713/REPORT.md) |
| `B-0714` — Viés do Estimador Straight-Through (STE) e Colapso de Modo em GANs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0714/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0714/REPORT.md) |
| `B-0715` — Erro de Discretização, Curvatura e NFE vs FID em Modelos de Difusão | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0715/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0715/REPORT.md) |
| `B-0716` — Barreira de Cruzamento de Trajetórias em Rectified Flow | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0716/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0716/REPORT.md) |
| `B-0717` — Quebra de Leis de Conservação em Simuladores Neurais de Física | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0717/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0717/REPORT.md) |
| `B-0718` — Erro Cumulativo e Aliasing em Operadores Neurais (FNO / DeepONet) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0718/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0718/REPORT.md) |
| `B-0719` — Modos de Falha e Rigidez de Gradiente Multi-Objetivo em PINNs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0719/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0719/REPORT.md) |
| `B-0720` — Barreira de Espectralidade em Redes Coordenadas (SIREN) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0720/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0720/REPORT.md) |
| `B-0721` — Explosão de Rigidez e Erro no Método Adjunto Reverso em Neural ODEs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0721/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0721/REPORT.md) |
| `B-0722` — Deriva de Energia e Transferabilidade em Potenciais Interatômicos Neurais | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0722/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0722/REPORT.md) |
| `B-0723` — Tríade Mortal em Aprendizado por Reforço e Viés de Superestimação em Q-Learning | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0723/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0723/REPORT.md) |
| `B-0724` — Explosão de Variância em Importance Sampling Off-Policy (Curse of Horizon) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0724/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0724/REPORT.md) |
| `B-0725` — Problema de Atribuição de Crédito Temporal e Recompensas Esparsas (Combination Lock) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0725/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0725/REPORT.md) |
| `B-0726` — Acúmulo de Erro de Modelo em MBRL e Coeficiente de Concentrabilidade em RL Offline | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0726/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0726/REPORT.md) |
| `B-0727` — Não-Estacionariedade em Aprendizado Multiagente | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0727/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0727/REPORT.md) |
| `B-0728` — Redundância de Lempel-Ziv (em dados reais estruturados) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0728/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0728/REPORT.md) |
| `B-0729` — Horizonte de Janela Deslizante em LZ77/LZMA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0729/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0729/REPORT.md) |
| `B-0730` — Parede de RAM de Dicionário em Compressão de Janela Gigante (LZMA / Zstd Memory Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0730/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0730/REPORT.md) |
| `B-0731` — Limite de Profundidade em Context-Tree Weighting (CTW) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0731/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0731/REPORT.md) |
| `B-0732` — Problema de Escape em PPM (Cleary-Witten) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0732/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0732/REPORT.md) |
| `B-0733` — Limite de Redundância de Huffman | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0733/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0733/REPORT.md) |
| `B-0734` — Limite de Precisão de ANS (Asymmetric Numeral Systems) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0734/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0734/REPORT.md) |
| `B-0735` — Sobrecarga de Renormalização em Codificação Aritmética Finita | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0735/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0735/REPORT.md) |
| `B-0736` — Sobrecarga de Metadados em Compressão de Micro-Blocos e Piso de Cabeçalho em Micro-Arquivos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0736/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0736/REPORT.md) |
| `B-0737` — Perda de Eficiência de Contexto em Compressão Paralela por Particionamento de Blocos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0737/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0737/REPORT.md) |
| `B-0738` — Aproximação de Gramática Mínima, Construção em Fluxo Contínuo e Limite de Re-Pair | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0738/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0738/REPORT.md) |
| `B-0739` — Minimização de Runs de BWT, Macro Schemes e Dicionário Estático Ótimo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0739/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0739/REPORT.md) |
| `B-0740` — Barreira de Acesso Aleatório em Dados Comprimidos (Rank/Select / SLP / Índice FM / r-Index / Árvores de Sufixos Comprimidas / LZ77 / Grafos de Wheeler) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0740/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0740/REPORT.md) |
| `B-0741` — Barreira de Compressão de Imagens por Entropia Perceptual (Ballé) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0741/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0741/REPORT.md) |
| `B-0742` — Barreira de Compressão de Nuvens de Pontos 3D (Octree / V-PCC), Campos de Luz 4D e Malhas Planares | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0742/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0742/REPORT.md) |
| `B-0743` — Saturação de Precisão em Compressão com Perdas Iterativa (Generation Loss) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0743/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0743/REPORT.md) |
| `B-0744` — Limite Empírico de Entropia do Texto Natural (~1–1,5 Bits/Caractere) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0744/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0744/REPORT.md) |
| `B-0745` — Aliasing (Serrilhamento Espectral), Vazamento Espectral e Fenômeno Picket-Fence na DFT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0745/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0745/REPORT.md) |
| `B-0746` — Ruído de Quantização, Limite SQNR, Distorção Delta-Sigma e Ciclos Limite em Filtros IIR | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0746/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0746/REPORT.md) |
| `B-0747` — Efeito Penhasco (Cliff Effect) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0747/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0747/REPORT.md) |
| `B-0748` — Piso de Erro, Conjuntos de Armadilha, Conjuntos Absorventes e Pseudopalavras em Decodificação LDPC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0748/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0748/REPORT.md) |
| `B-0749` — Complexidade Exponencial de Viterbi | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0749/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0749/REPORT.md) |
| `B-0750` — Overhead de Grau em Códigos Fountain / LT / Raptor | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0750/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0750/REPORT.md) |
| `B-0751` — Barreira de Deconvolução de Movimento (Motion Blur Zeros) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0751/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0751/REPORT.md) |
| `B-0752` — Problema da Abertura em Estimação de Fluxo Óptico | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0752/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0752/REPORT.md) |
| `B-0753` — Ambiguidade de Correspondência Estéreo em Superfícies Sem Textura | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0753/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0753/REPORT.md) |
| `B-0754` — Desenrolamento de Fase (Phase Unwrapping) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0754/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0754/REPORT.md) |

- **Progresso:** `608 / 811` (74.9692%). 535 `VERIFIED_BROKEN`, 73 `VERIFIED_PARADIGM_SHIFT`, 0 `VERIFIED_FRONTIER_LIMIT`, 203 `PENDING`.
- **Seções:** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32. **Prioridades:** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25.
- **Benchmarks Tipo B** (dependem de tempo de parede/hardware) ficam em [`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) quando o PC está em uso; Tipo A (contadores exatos determinísticos) roda sempre.

---

## 📜 Histórico de Releases

<details>
<summary><b>v0.7.5 — Auditoria 29/29, Zero-Zig, Axia v0.8–v0.9.5, Axia-ZL0 &amp; Mako Omni-Evolution G3.5 (<code>EXP-074..081</code>) · <code>docs/RELEASE_NOTES_v0.7.5.md</code></b></summary>

- 29/29 achados da auditoria UI/Backend resolvidos (`0` `pageerror`, `0` HTTP 500, Zero-Zig com 14 DLLs estampadas, bloqueio shell-injection, Modo Anônimo `delta=0`, slider RAM `1536 MiB`, responsividade `390×844`/`768×1024`), evolução Axia `v0.8–v0.9.5` (`Axia-IR` SSA, `@no_mul` IR, Arenas `O(1)`, `@SoA`, `PolyΔ Q24.8`), codec bijetivo `Axia-ZL0` (`0` pesos descartados, `1.511 MiB` com `KDA` residente) e 10 domínios `.axed75` + `EEVEE`. Notas: [`docs/RELEASE_NOTES_v0.7.5.md`](docs/RELEASE_NOTES_v0.7.5.md).

</details>

<details>
<summary><b>v0.7.4 → v0.7.0 — Auto-Update 1-Clique, 100% Mako, Hyper-Forge, Mako Lab &amp; Browser HUD (<code>EXP-038..065</code>)</b></summary>

- **`v0.7.4`** ([notas](docs/RELEASE_NOTES_v0.7.4.md)): Auto-update em 1 clique na interface (`SHA-256`), migração 100% `mako/`, `Mako obl 1.0` ativo desde a 1ª mensagem, `Axia Hyper-Forge` (`EXP-061..065`) e `Mako Overdrive G2` (`EXP-052`).
- **`v0.7.3`** ([notas](docs/RELEASE_NOTES_v0.7.3.md)): Paridade Claude.ai, `Mako obl 1.0` sem limites de tokens, Modo Estudo reforçado e `forge_fast` C99 AVX2 (`~18–20×`).
- **`v0.7.2`** ([notas](docs/RELEASE_NOTES_v0.7.2.md)): CRUD de projetos/threads, interações de sidebar, `CREATE_NO_WINDOW` global.
- **`v0.7.1`** ([notas](docs/RELEASE_NOTES_v0.7.1.md)): Mako Lab cronometrado, `IntentAmplifier` Anti-Slop e `Self-Upgrade` governado (`EXP-039` 3/3).
- **`v0.7.0`** ([notas](docs/RELEASE_NOTES_v0.7.0.md)): Mako Browser Study, Chrome Companion HUD, `GameSense` 3 marchas e `@excelencia v2` (`EXP-038` 3/3).

</details>

<details>
<summary><b>v0.6.7 → v0.4.0-alpha — Forja Anti-Crash, Endurecimento Total &amp; Fundação</b></summary>

- **`v0.6.7`** ([notas](docs/RELEASE_NOTES_v0.6.7.md)): Forja Anti-Crash `seek/readinto` (`0 mmap`), Watchdog `75%` RAM, `kimi_k31_axpkg65` (`EXP-037` 3/3).
- **`v0.6.6`** ([notas](docs/RELEASE_NOTES_v0.6.6.md)): Operação Endurecimento Total (`EXP-036` 3/3) — `forge-local-k31` com `--layers 19-23` e `--storage-mode split`, `MX4Engine ≤ 200 MiB`, DBSP persistente.
- **`v0.6.5`** ([notas](docs/RELEASE_NOTES_v0.6.5.md)): LocalForge Split 72 GiB, `MXFP6/T-CSD` 0-MUL, Storage Livre (`EXP-035` 8/8).
- **`v0.6.4`** ([notas](docs/RELEASE_NOTES_v0.6.4.md)): DPAPI Vault, GitHub/SonarCloud, `RepoEngineer`, Radar Proativo (`EXP-034`).
- **`v0.6.3`** ([notas](docs/RELEASE_NOTES_v0.6.3.md)): `G_rms`, `DFlash2` (`EXP-032`), `Axia-Mesh` MLS-Diode (`EXP-033`).
- **`v0.6.2`** ([notas](docs/RELEASE_NOTES_v0.6.2.md)), **`v0.6.1`** ([notas](docs/RELEASE_NOTES_v0.6.1.md)), **`v0.6.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.6.0-alpha.md)), **`v0.5.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.5.0-alpha.md)), **`v0.4.1-alpha`** ([notas](docs/RELEASE_NOTES_v0.4.1-alpha.md)), **`v0.4.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.4.0-alpha.md)).

</details>

<p align="center">
  <sub>Axia · Mako Studio · Cálculo ΔΦ — 0-MUL, Zero-Descarte, proveniência formal, engenharia local-first e ciência reproduzível.</sub>
</p>
