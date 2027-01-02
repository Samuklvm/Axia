<p align="center">
  <a href="README.md"><img alt="Português (BR)" src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-ATIVO-D97757?style=for-the-badge&labelColor=141413"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-switch-262624?style=for-the-badge&labelColor=141413"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-switch-262624?style=for-the-badge&labelColor=141413"></a>
</p>

<a id="axia-pt"></a>

# Axia Barriers — Controle e Verificação das 5.663 Barreiras

Sistema de controle da **DIRETRIZ MESTRA DE EXECUÇÃO**: cada item de
`Barreiras pra quebrar.txt` (SHA-256 `b3684dfb9ae3bf2f402f56aa5059d4c081511b4355849765b0433b5c2dadb2a1`)
recebe um ID `B-0001` … `B-5663` e só muda para `VERIFIED` quando o auditor
automático `audit_barrier.py` executa e aprova as **7 camadas** com evidência
bruta salva em disco.

## Estado atual

| Métrica | Valor |
|---|---:|
| Itens totais | 5.663 |
| `VERIFIED` (7/7 PASS) | 9 |
| `AWAITING_IDLE_BENCHMARK` | 0 |
| `PENDING` | 5.654 |
| Evidência legada (`modelo` / `parcial` / `piloto`) | 33 (9 / 21 / 3) |

### Verificadas

| ID | Barreira | Relatório |
|---|---|---|
| `B-0001` | Princípio de Landauer | [`proof_report.json`](barriers/B-0001/proof_report.json) · [`REPORT.md`](barriers/B-0001/REPORT.md) |
| `B-0002` | Segunda Lei da Termodinâmica (Entropia Física) | [`proof_report.json`](barriers/B-0002/proof_report.json) · [`REPORT.md`](barriers/B-0002/REPORT.md) |
| `B-0003` | Limite de Koomey (eficiência energética × Landauer) | [`proof_report.json`](barriers/B-0003/proof_report.json) · [`REPORT.md`](barriers/B-0003/REPORT.md) |
| `B-0004` | Barreira Térmica (Dark Silicon) | [`proof_report.json`](barriers/B-0004/proof_report.json) · [`REPORT.md`](barriers/B-0004/REPORT.md) |
| `B-0005` | Entropia de Shannon | [`proof_report.json`](barriers/B-0005/proof_report.json) · [`REPORT.md`](barriers/B-0005/REPORT.md) |
| `B-0006` | Teorema de Shannon-Hartley | [`proof_report.json`](barriers/B-0006/proof_report.json) · [`REPORT.md`](barriers/B-0006/REPORT.md) |
| `B-0007` | Entropia de Von Neumann | [`proof_report.json`](barriers/B-0007/proof_report.json) · [`REPORT.md`](barriers/B-0007/REPORT.md) |
| `B-0008` | Limite de Holevo | [`proof_report.json`](barriers/B-0008/proof_report.json) · [`REPORT.md`](barriers/B-0008/REPORT.md) |
| `B-0009` | Limite de Bremermann | [`proof_report.json`](barriers/B-0009/proof_report.json) · [`REPORT.md`](barriers/B-0009/REPORT.md) |

> **Honestidade:** evidência legada do catálogo antigo **não** conta como
> `VERIFIED`. `VERIFIED` significa que as 7 camadas passaram para aquele ID,
> com prova simbólica, numérica de 100 dígitos, adversarial, implementação
> Axia real, benchmark e regressão. Não significa violação de lei física.

## Estrutura

```text
axia_barriers/
├── ledger/
│   ├── barreiras_fonte.txt        # original íntegro (hash fixado)
│   ├── barriers_master.json       # 5663 itens, ordem, linha, bloco, texto exato, status
│   ├── pending_idle_benchmarks.json
│   └── global_metrics.json
├── tools/
│   ├── parse_barriers.py          # extrai e valida 100% dos itens
│   ├── safe_runner.py             # tetos de CPU/RAM/prioridade para todo comando pesado
│   ├── system_telemetry.py        # gate de janela ociosa para benchmarks Tipo B
│   ├── math_verifier.py           # SymPy + mpmath 100 dps + intervalo + Z3
│   └── audit_barrier.py           # auditor automático das 7 camadas
└── barriers/
    └── B-XXXX/
        ├── spec.md                # Camada 1: enunciado exato, hipóteses, mecanismo Axia
        ├── manifest.json          # comandos e classificação de cada camada
        ├── verify_symbolic.py     # Camada 2
        ├── verify_numeric.py      # Camada 3
        ├── verify_adversarial.py  # Camada 4
        ├── verify_axia.py         # Camada 5 (compila e executa código Axia real)
        ├── benchmark_axia.py      # Camada 6 (Tipo A sempre; Tipo B só em janela limpa)
        ├── verify_regression.py   # Camada 7 (regressão global)
        ├── attempts.log
        ├── raw_outputs/
        ├── proof_report.json      # gerado apenas por audit_barrier.py
        └── REPORT.md              # pt / en / zh-CN / ja
```

## Comandos

```sh
python -X utf8 axia_barriers/tools/parse_barriers.py            # gera/atualiza o ledger
python -X utf8 axia_barriers/tools/parse_barriers.py --check    # valida contra a fonte
python -X utf8 axia_barriers/tools/math_verifier.py selftest    # autoteste das provas
python -X utf8 axia_barriers/tools/system_telemetry.py          # telemetria rápida
python -X utf8 axia_barriers/tools/safe_runner.py -- py -c "print('ok')"
python -X utf8 axia_barriers/tools/audit_barrier.py B-0001      # auditoria das 7 camadas
```

Camadas que precisam de janela ociosa (Tipo B) ficam em
`ledger/pending_idle_benchmarks.json` quando o PC está em uso; o trabalho
Tipo A continua normalmente, sem travar a máquina.

<a id="axia-en"></a>

# Axia Barriers — Control and Verification of the 5,663 Barriers

Control system for the **MASTER EXECUTION DIRECTIVE**. Every item of
`Barreiras pra quebrar.txt` receives an ID `B-0001` … `B-5663` and is only
marked `VERIFIED` after the automatic auditor `audit_barrier.py` runs and
approves all **7 layers** with raw evidence stored on disk.

## Current state

| Metric | Value |
|---|---:|
| Total items | 5,663 |
| `VERIFIED` (7/7 PASS) | 9 |
| `AWAITING_IDLE_BENCHMARK` | 0 |
| `PENDING` | 5,654 |
| Legacy evidence (`modelo` / `parcial` / `piloto`) | 33 (9 / 21 / 3) |

### Verified

| ID | Barrier | Report |
|---|---|---|
| `B-0001` | Landauer's principle | [`proof_report.json`](barriers/B-0001/proof_report.json) · [`REPORT.md`](barriers/B-0001/REPORT.md#axia-en) |
| `B-0002` | Second Law of Thermodynamics (Physical Entropy) | [`proof_report.json`](barriers/B-0002/proof_report.json) · [`REPORT.md`](barriers/B-0002/REPORT.md#axia-en) |
| `B-0003` | Koomey's Limit (energy efficiency × Landauer) | [`proof_report.json`](barriers/B-0003/proof_report.json) · [`REPORT.md`](barriers/B-0003/REPORT.md#axia-en) |
| `B-0004` | Thermal Barrier (Dark Silicon) | [`proof_report.json`](barriers/B-0004/proof_report.json) · [`REPORT.md`](barriers/B-0004/REPORT.md#axia-en) |
| `B-0005` | Shannon Entropy | [`proof_report.json`](barriers/B-0005/proof_report.json) · [`REPORT.md`](barriers/B-0005/REPORT.md#axia-en) |
| `B-0006` | Shannon-Hartley Theorem | [`proof_report.json`](barriers/B-0006/proof_report.json) · [`REPORT.md`](barriers/B-0006/REPORT.md#axia-en) |
| `B-0007` | Von Neumann Entropy | [`proof_report.json`](barriers/B-0007/proof_report.json) · [`REPORT.md`](barriers/B-0007/REPORT.md#axia-en) |
| `B-0008` | Holevo Bound | [`proof_report.json`](barriers/B-0008/proof_report.json) · [`REPORT.md`](barriers/B-0008/REPORT.md#axia-en) |
| `B-0009` | Bremermann's Limit | [`proof_report.json`](barriers/B-0009/proof_report.json) · [`REPORT.md`](barriers/B-0009/REPORT.md#axia-en) |

> **Honesty:** legacy evidence from the old catalog does **not** count as
> `VERIFIED`. `VERIFIED` means the 7 layers passed for that ID: symbolic
> proof, 100-digit numeric verification, adversarial battery, real Axia
> implementation, benchmark and regression. It does not mean a physical law
> was violated.

## Commands

```sh
python -X utf8 axia_barriers/tools/parse_barriers.py --check
python -X utf8 axia_barriers/tools/audit_barrier.py B-0001
```

Type B benchmarks (wall-clock / hardware sensitive) are queued in
`ledger/pending_idle_benchmarks.json` whenever the PC is busy; Type A work
keeps running without disturbing the machine.

<a id="axia-zh"></a>

# Axia Barriers —— 5,663 项障碍的控制与验证

这是 **DIRETRIZ MESTRA DE EXECUÇÃO** 的控制系统。`Barreiras pra quebrar.txt`
中的每一项都有 ID `B-0001` … `B-5663`；只有自动审计器 `audit_barrier.py`
执行并通过全部 **7 层**（原始证据保存在磁盘上）后，状态才会变为 `VERIFIED`。

## 当前状态

| 指标 | 数值 |
|---|---:|
| 总条目 | 5,663 |
| `VERIFIED`（7/7 通过） | 9 |
| `AWAITING_IDLE_BENCHMARK` | 0 |
| `PENDING` | 5,654 |
| 历史证据（`modelo` / `parcial` / `piloto`） | 33（9 / 21 / 3） |

### 已验证

| ID | 障碍 | 报告 |
|---|---|---|
| `B-0001` | 兰道尔原理 | [`proof_report.json`](barriers/B-0001/proof_report.json) · [`REPORT.md`](barriers/B-0001/REPORT.md#axia-zh) |
| `B-0002` | 热力学第二定律（物理熵） | [`proof_report.json`](barriers/B-0002/proof_report.json) · [`REPORT.md`](barriers/B-0002/REPORT.md#axia-zh) |
| `B-0003` | 库米极限（能效 × 兰道尔） | [`proof_report.json`](barriers/B-0003/proof_report.json) · [`REPORT.md`](barriers/B-0003/REPORT.md#axia-zh) |
| `B-0004` | 热屏障（暗硅） | [`proof_report.json`](barriers/B-0004/proof_report.json) · [`REPORT.md`](barriers/B-0004/REPORT.md#axia-zh) |
| `B-0005` | 香农熵 | [`proof_report.json`](barriers/B-0005/proof_report.json) · [`REPORT.md`](barriers/B-0005/REPORT.md#axia-zh) |
| `B-0006` | 香农-哈特利定理 | [`proof_report.json`](barriers/B-0006/proof_report.json) · [`REPORT.md`](barriers/B-0006/REPORT.md#axia-zh) |
| `B-0007` | 冯·诺依曼熵 | [`proof_report.json`](barriers/B-0007/proof_report.json) · [`REPORT.md`](barriers/B-0007/REPORT.md#axia-zh) |
| `B-0008` | Holevo 界 | [`proof_report.json`](barriers/B-0008/proof_report.json) · [`REPORT.md`](barriers/B-0008/REPORT.md#axia-zh) |
| `B-0009` | Bremermann 极限 | [`proof_report.json`](barriers/B-0009/proof_report.json) · [`REPORT.md`](barriers/B-0009/REPORT.md#axia-zh) |

> **诚实声明：** 旧目录中的历史证据**不**计为 `VERIFIED`。`VERIFIED`
> 表示该 ID 的 7 层全部通过：符号证明、100 位高精度数值验证、对抗测试、
> 真实 Axia 实现、基准测试和回归。它不表示物理定律被违反。

## 命令

```sh
python -X utf8 axia_barriers/tools/parse_barriers.py --check
python -X utf8 axia_barriers/tools/audit_barrier.py B-0001
```

B 类基准测试（依赖实际耗时/硬件）在电脑繁忙时进入
`ledger/pending_idle_benchmarks.json` 队列；A 类工作继续进行，不干扰机器使用。

<a id="axia-ja"></a>

# Axia Barriers — 5,663 の障壁の管理と検証

これは **DIRETRIZ MESTRA DE EXECUÇÃO** の管理システムです。
`Barreiras pra quebrar.txt` の各項目に ID `B-0001` … `B-5663` を割り当て、
自動監査器 `audit_barrier.py` が **7 つの層**をすべて実行・承認し、生の証拠を
ディスクに保存した場合にのみ `VERIFIED` になります。

## 現在の状態

| 指標 | 値 |
|---|---:|
| 総項目数 | 5,663 |
| `VERIFIED`（7/7 PASS） | 9 |
| `AWAITING_IDLE_BENCHMARK` | 0 |
| `PENDING` | 5,654 |
| 過去の証拠（`modelo` / `parcial` / `piloto`） | 33（9 / 21 / 3） |

### 検証済み

| ID | 障壁 | レポート |
|---|---|---|
| `B-0001` | ランダウアーの原理 | [`proof_report.json`](barriers/B-0001/proof_report.json) · [`REPORT.md`](barriers/B-0001/REPORT.md#axia-ja) |
| `B-0002` | 熱力学第二法則（物理エントロピー） | [`proof_report.json`](barriers/B-0002/proof_report.json) · [`REPORT.md`](barriers/B-0002/REPORT.md#axia-ja) |
| `B-0003` | クーミー限界（エネルギー効率 × ランダウアー） | [`proof_report.json`](barriers/B-0003/proof_report.json) · [`REPORT.md`](barriers/B-0003/REPORT.md#axia-ja) |
| `B-0004` | 熱障壁（ダークシリコン） | [`proof_report.json`](barriers/B-0004/proof_report.json) · [`REPORT.md`](barriers/B-0004/REPORT.md#axia-ja) |
| `B-0005` | シャノンエントロピー | [`proof_report.json`](barriers/B-0005/proof_report.json) · [`REPORT.md`](barriers/B-0005/REPORT.md#axia-ja) |
| `B-0006` | シャノン–ハートレー定理 | [`proof_report.json`](barriers/B-0006/proof_report.json) · [`REPORT.md`](barriers/B-0006/REPORT.md#axia-ja) |
| `B-0007` | フォン・ノイマンエントロピー | [`proof_report.json`](barriers/B-0007/proof_report.json) · [`REPORT.md`](barriers/B-0007/REPORT.md#axia-ja) |
| `B-0008` | Holevo 限界 | [`proof_report.json`](barriers/B-0008/proof_report.json) · [`REPORT.md`](barriers/B-0008/REPORT.md#axia-ja) |
| `B-0009` | ブレーマーマン限界 | [`proof_report.json`](barriers/B-0009/proof_report.json) · [`REPORT.md`](barriers/B-0009/REPORT.md#axia-ja) |

> **誠実性：** 旧カタログの過去の証拠は `VERIFIED` には数えません。
> `VERIFIED` は 7 層（記号証明、100 桁数値検証、敵対的テスト、実際の Axia
> 実装、ベンチマーク、回帰）のすべてが合格したことを意味し、物理法則に
> 違反したことを意味しません。

## コマンド

```sh
python -X utf8 axia_barriers/tools/parse_barriers.py --check
python -X utf8 axia_barriers/tools/audit_barrier.py B-0001
```

B 種ベンチマーク（実時間・ハードウェア依存）は PC 使用中には
`ledger/pending_idle_benchmarks.json` に保留されます。A 種の作業は
マシンを妨げずに続行します。
