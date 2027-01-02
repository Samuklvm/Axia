# Axia Core

Axia（`.ax`）で書かれた自律コンパイラ。Linux と Windows の x64／ARM64 向け。コンパイラ、型検査器、コード生成器、ELF64/PE32+ 出力、ランタイムはすべて `axia/` にあります。

## 2026-01-02 整理後の実態

- 旧 811「検証済みバリア」モデルは一括テンプレートによる演出でした。808 個のテンプレート `.ax` テストと 43,004 個のバリアディレクトリ内ファイルを削除しました。
- `axia/testes/` には 42 個のコアテスト（`b0010_ieee754.ax`、`bremermann.ax`、`koomey_b1.ax` を含む）と `rejeitar/`、`erros/` のみを残しました。
- `Barreiras_Axia_Filtradas.txt` は課題カタログとしてのみ保持します。Axia コアへの実装と `milestones/` の報告書なしに、解決済みとは主張しません。
- 再現可能な成果物と Axia コアの実際の `git diff` なしに、性能・カバレッジ・検証の数値を公表しません。

## ビルドとテスト

```powershell
# Windows x64（開始バイナリは axia/bin に同梱）
axia\bin\windows-x64\axia.exe build axia\axia.ax -o axia2.exe
axia2.exe build axia\axia.ax -o axia3.exe
# axia2.exe と axia3.exe は開始バイナリとビット単位で一致すること

# コアテストの一例
axia2.exe build axia\testes\nucleo.ax -o nucleo.exe
.\nucleo.exe
```

完全な自己コンパイルとコアテストの流れは `.github/workflows/axia-core.yml` にあります。コンパイラ詳細：[`axia/README.md`](axia/README.md)。リポジトリ規則：[`AGENTS.md`](AGENTS.md) と [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md)。

## M-01 — 実ローカル推論コア

次のエンジニアリング段階（厳密な順序）：

1. **M-01A** — アラインメント済みゼロ GC アリーナ、アラインメント済みブロック I/O、固定バッファ複数ファイルストリーミング、RSS 上限の証明。
2. **M-01B** — グループ単位のネイティブ Q4/Q2 パッキング、スーパーウェイト保護、実バイナリカートリッジ。
3. **M-01C** — 行列を具現化しない融合逆量子化 GEMV、NumPy FP64 と 100 桁 `mpmath` で検証。
4. **M-01D** — 上限付き LRU/LFU キャッシュ、先読み、実 I/O 計測を備えたアウトオブコア MoE スケジューラ。

各サブマイルストーンは、コアでコンパイルされ全テストに合格し、`milestones/M-01X/REPORT.md` をコミットして初めて次へ進みます。
