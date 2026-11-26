# Resource Graph 与 CostDB 单模块实验（Pilot）——执行回答

> 状态：**PILOT ONLY / PARTIAL**。8 profiles、30 个真实 SWE-smith 任务、1 seed、dependency-view 容量 2；Full（64/500/3 seeds/100 pairs）未运行。所有数字来自本轮真实执行。

## 一句话结论

RG 的增量几乎全部来自整环境复用（RG2≈RG1，makespan 1.11×）；CostDB 能赢 FIFO/Random/Similarity，但**输给最简单的 Same-profile First**（C4 277.3 s vs C3 270.4 s）；三模块在线合计 1.99×，但计入 CTDP 预准备后只有 0.62×。

## Resource Graph

| Method | Env total | Batch makespan | Valid | Cache hit/miss |
|---|---:|---:|---:|---:|
| RG0 Fresh | 491.2 s | 601.3 s | 30/30 | 0/30 |
| RG1 Whole-Env Reuse | 463.2 s | 540.1 s | 30/30 | 6/24 |
| RG2 Resource Graph | 451.7 s | 540.0 s | 30/30 | 6/24 |

- RG2 vs RG0：env 1.09×，makespan 1.11×。
- RG1 vs RG2：makespan 1.00×；本 workload 没有共享 dependency-view key，跨 profile 部分复用未验证。

## CostDB

| Policy | Batch makespan | Valid |
|---|---:|---:|
| FIFO | 540.0 s | 30/30 |
| Random | 626.2 s | 30/30 |
| Similarity | 340.1 s | 30/30 |
| Same-profile First | 270.4 s | 30/30 |
| CostDB | 277.3 s | 30/30 |

C4 vs FIFO 1.95×、Random 2.26×、Similarity 1.23×、Same-profile First **0.98×**；决策开销 2 ms 总量。

## 累计消融

| Method | Offline prep | Online makespan | Total incl. prep |
|---|---:|---:|---:|
| A0 Native Prewarm + Fresh | 163.8 s | 552.2 s | 716.0 s |
| A1 + CTDP | 869.3 s | 601.3 s | 1470.6 s |
| A2 + RG | 869.3 s | 540.0 s | 1409.3 s |
| A3 + CostDB | 869.3 s | 277.3 s | 1146.6 s |

- CTDP 边际在线 0.92×（负），RG 1.11×，CostDB 1.95×，Overall 在线 1.99×；含准备 0.62×。
- 预测：n=145，MAE 78.5 s，median 34.1 s，P95 226.2 s，bias +77.6 s，Spearman 0.655。

## 边界

- 没有 100-pair × 3 重复、500 tasks、3 seeds、64 profiles；没有 browser/DB 常驻对象。
- CostDB 沿用 Phase 4 历史先验，未重新校准；预测含 build/invalidation 成本，与实际只测 dependency-view + test 的口径不同。
- 详细表/图/原始记录见 [final_report.md](final_report.md) 与 `analysis/`。
