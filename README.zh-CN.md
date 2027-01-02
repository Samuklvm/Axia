# Axia Core

用 Axia（`.ax`）编写的自治编译器，面向 Linux 和 Windows 的 x64 与 ARM64。编译器、类型检查器、代码生成器、ELF64/PE32+ 写出器和运行时都位于 `axia/`。

## 2026-01-02 清理后的真实状态

- 旧的 811 个“已验证屏障”模型属于批量走过场：已删除 808 个模板 `.ax` 测试和 43,004 个屏障目录文件。
- 在 `axia/testes/` 中仅保留 42 个核心测试（包括 `b0010_ieee754.ax`、`bremermann.ax`、`koomey_b1.ax`）以及 `rejeitar/` 和 `erros/`。
- `Barreiras_Axia_Filtradas.txt` 仅作为问题参考目录保留。没有 Axia 核心中的真实实现和 `milestones/` 下的报告，不得声称任何条目已解决。
- 没有可复现产物和 Axia 核心的真实 `git diff`，不得发布任何性能、覆盖率或验证数字。

## 构建与测试

```powershell
# Windows x64（起始二进制已位于 axia/bin）
axia\bin\windows-x64\axia.exe build axia\axia.ax -o axia2.exe
axia2.exe build axia\axia.ax -o axia3.exe
# axia2.exe 与 axia3.exe 必须与起始二进制逐位一致

# 一个核心测试
axia2.exe build axia\testes\nucleo.ax -o nucleo.exe
.\nucleo.exe
```

完整的自举和核心测试流程见 `.github/workflows/axia-core.yml`。编译器说明：[`axia/README.md`](axia/README.md)。仓库规则：[`AGENTS.md`](AGENTS.md) 和 [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md)。

## M-01 — 真实本地推理核心

下一工程阶段，严格按顺序：

1. **M-01A** — 对齐零 GC 竞技场、对齐块 I/O、固定缓冲多文件流与 RSS 上限证明。
2. **M-01B** — 原生分组 Q4/Q2 打包、超级权重保护和真实二进制张量包。
3. **M-01C** — 不物化矩阵的融合反量化 GEMV，使用 NumPy FP64 和 100 位 `mpmath` 验证。
4. **M-01D** — 带有限 LRU/LFU 缓存、预取和真实 I/O 测量的 out-of-core MoE 调度器。

每个子里程碑只有在核心中编译通过、全部测试通过并提交 `milestones/M-01X/REPORT.md` 后才进入下一阶段。
