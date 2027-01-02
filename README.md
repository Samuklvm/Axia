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
| [`axia_barriers/`](axia_barriers/README.md) | Controle das 5.663 barreiras com auditoria de 7 camadas (L1–L7): B-0001 (Landauer), B-0002 (Segunda Lei), B-0003 (Limite de Koomey), B-0004 (Dark Silicon), B-0005 (Entropia de Shannon), B-0006 (Teorema de Shannon-Hartley), B-0007 (Entropia de Von Neumann), B-0008 (Limite de Holevo) e B-0009 (Limite de Bremermann) `VERIFIED (7/7 PASS)`; `9/5.663` verificadas. |

---

## 🧱 Barreiras — Controle e Verificação

[`axia_barriers/`](axia_barriers/README.md) acompanha os **5.663** itens de `Barreiras pra quebrar.txt` (`B-0001`…`B-5663`). Cada item só muda para `VERIFIED` quando `audit_barrier.py` executa e aprova as **7 camadas** com evidência bruta em disco (especificação L1, simbólica L2 SymPy/Z3, numérica L3 mpmath 100 dps + intervalo, adversarial L4 ≥1000 casos com seed, implementação Axia real L5, benchmark L6, regressão global L7).

| Barreira | Status | Prova |
| :--- | :--- | :--- |
| `B-0001` — Princípio de Landauer | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0001/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0001/REPORT.md) |
| `B-0002` — Segunda Lei da Termodinâmica (Entropia Física) | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0002/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0002/REPORT.md) |
| `B-0003` — Limite de Koomey (eficiência energética × Landauer) | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0003/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0003/REPORT.md) |
| `B-0004` — Barreira Térmica (Dark Silicon) | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0004/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0004/REPORT.md) |
| `B-0005` — Entropia de Shannon | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0005/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0005/REPORT.md) |
| `B-0006` — Teorema de Shannon-Hartley | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0006/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0006/REPORT.md) |
| `B-0007` — Entropia de Von Neumann | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0007/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0007/REPORT.md) |
| `B-0008` — Limite de Holevo | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0008/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0008/REPORT.md) |
| `B-0009` — Limite de Bremermann | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0009/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0009/REPORT.md) |
| Demais | `PENDING` (5.654) | — |

- **Progresso:** `9 / 5.663` (0,1589%). Evidência legada do catálogo (`modelo`/`parcial`/`piloto`) não conta como `VERIFIED`.
- **Mecanismo Axia (B-0001):** `@reversivel(4)` prova a bijeção da erosão reversível `(x,m) → (m, x⊕m)` em tempo de compilação; o apagamento sem memória é rejeitado com colisão. [`axia/testes/landauer.ax`](axia/testes/landauer.ax) está na suíte de testes do Core.
- **Benchmarks Tipo B** (dependem de tempo de parede/hardware) ficam em [`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) quando o PC está em uso; Tipo A (contadores exatos) roda sempre.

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
