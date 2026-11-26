from __future__ import annotations
import csv, json, statistics
from pathlib import Path

BASE = Path("/mnt/Data/xingkun/node-lite/ctdp_only")
OUT = BASE / "analysis"
summary = json.load(open(OUT / "summary.json"))
main = {r["method"]: r for r in summary["main"]}
speed = {r["baseline"]: r for r in summary["speedup"]}
dedup = summary["dedup"]
corr = summary["correctness"]
cfg = summary["run_config"]
val = summary["ctdp_validation"]
stages = summary["ctdp_stages"]
install_runs = [json.loads(l) for l in open(BASE / "install_runs.jsonl")]
per_pm = list(csv.DictReader(open(OUT / "per_pm_results.csv")))


def s(x, n=1):
    return f"{x:.{n}f}" if isinstance(x, (int, float)) else str(x)


def gb(x):
    return f"{x/1e9:.2f} GB" if x else "0"


def pct(x, n=1):
    return f"{x:.{n}f}%" if isinstance(x, (int, float)) else "NA"


methods = ["B0", "B1", "B2", "M"]
labels = {"B0": "B0 Fresh Install", "B1": "B1 Native PM Cache", "B2": "B2 Native PM Prewarm", "M": "M CTDP"}

lines: list[str] = []
lines.append("# CTDP 单模块实验报告（Pilot）\n")
lines.append(f"执行日期：2026-11-26　主机：`{json.load(open(BASE/'hardware.json'))['hostname']}`　"
             f"工作负载：{len(cfg['order'])} 个代表 profile × 2 轮 × 1 次独立运行\n")
lines.append("\n> **实验状态：PILOT ONLY / PARTIAL。** 本轮完成了 10 个代表 profile 的 B0/B1/B2/M 真实安装对照（2 轮、1 次独立运行），"
             "未执行 Full（64 profile × 3 次独立运行）。所有数字来自本轮真实执行；未运行项标 NOT RUN，不用历史 Phase 1 数字替代。\n")

# ---------------- 主表 ----------------
lines.append("\n## 1. 主结果（Table 1）\n")
lines.append("| Method | Offline prep ↓ (s) | Round 1 batch ↓ (s) | Round 2 batch ↓ (s) | Total (2 rounds) ↓ (s) | Internet bytes ↓ | Persistent storage ↓ | Ready / Attempted ↑ |\n")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|\n")
for m in methods:
    r = main.get(m)
    if not r: continue
    lines.append(f"| {labels[m]} | {s(r['offline_prep_s'])} | {s(r['round1_batch_s'])} | {s(r['round2_batch_s'])} | "
                 f"{s(r['total_2rounds_s'])} | {gb(r['internet_bytes'])} | {gb(r['persistent_storage_bytes'])} | "
                 f"{r['ready']} / {r['attempted']} |\n")
lines.append("\n- `Total` = offline prep + round1 + round2；batch 为真实串行墙钟（单 worker，无排队等待）。\n")
lines.append("- `Internet bytes` 为 HTTP 代理 wire bytes（含 TLS 开销），M 的 offline 段用 CTDP prefetch 的 payload bytes，二者口径不同，见第 3 节。\n")
cs = summary.get("common_subset", {})
if cs:
    lines.append(f"\n### 1.1 共同成功子集（排除依赖集合不一致的 {', '.join(x.split('/')[-1] for x in cs['excluded_profiles'])}，共 {cs['profiles']} 个 profile）\n")
    lines.append("| Method | Offline prep (s) | Round 1 (s) | Round 2 (s) | Total (s) | Internet | Ready |\n")
    lines.append("|---|---:|---:|---:|---:|---:|---:|\n")
    for r in cs["main"]:
        lines.append(f"| {labels.get(r['method'], r['method'])} | {s(r['offline_prep_s'])} | {s(r['round1_batch_s'])} | {s(r['round2_batch_s'])} | "
                     f"{s(r['total_2rounds_s'])} | {gb(r['internet_bytes'])} | {r['ready']}/{r['attempted']} |\n")
    for r in cs.get("speedup", []):
        lines.append(f"- M vs {r['baseline']}（共同子集）：R1 `{s(r['online_r1_speedup'],2)}×`、R2 `{s(r['online_r2_speedup'],2)}×`、"
                     f"两轮总成本 `{s(r['total_2rounds_speedup'],2)}×`。\n")


# ---------------- speedup ----------------
lines.append("\n## 2. 加速与流量/存储变化（speedup.csv）\n")
lines.append("| Baseline | Online R1 speedup | Online R2 speedup | Total (2 rounds) speedup | Internet reduction | M / baseline storage |\n")
lines.append("|---|---:|---:|---:|---:|---:|\n")
for b in ("B0", "B1", "B2"):
    r = speed.get(b)
    if not r: continue
    red = r['internet_reduction_pct']
    red_txt = (f"减少 {abs(red):.1f}%" if red is not None and red >= 0 else f"增加 {abs(red):.1f}%") if red is not None else "NA"
    st = f"{s(r['storage_ratio_M_over_baseline'],2)}×" if r.get('storage_ratio_M_over_baseline') is not None else "N/A（B0 不留缓存）"
    lines.append(f"| {b} | {s(r['online_r1_speedup'],2)}× | {s(r['online_r2_speedup'],2)}× | "
                 f"{s(r['total_2rounds_speedup'],2)}× | {red_txt} | {st} |\n")

# ---------------- per PM ----------------
lines.append("\n## 3. 按 Package Manager 拆分（Table 2）\n")
lines.append("| Package manager | Method | Round | n | P50 (s) | P95 (s) | Success |\n")
lines.append("|---|---|---:|---:|---:|---:|---:|\n")
for r in per_pm:
    lines.append(f"| {r['package_manager']} | {r['method']} | {r['round']} | {r['n']} | "
                 f"{s(float(r['p50_ms'])/1000)} | {s(float(r['p95_ms'])/1000)} | {r['success']} |\n")

# ---------------- per profile (round 2) ----------------
try:
    pp = list(csv.DictReader(open(OUT / "per_profile.csv")))
    keys = {(r["profile_id"], r["method"]): float(r["install_to_ready_ms"]) for r in pp if r["round"] == "2"}
    prof_ids = sorted({r["profile_id"] for r in pp})
    lines.append("\n### 3.1 逐 profile 的第二轮安装耗时\n")
    lines.append("| Profile | PM | B1 r2 (s) | B2 r2 (s) | M r2 (s) | M/B1 | M/B2 |\n")
    lines.append("|---|---|---:|---:|---:|---:|---:|\n")
    for pid in prof_ids:
        b1 = keys.get((pid, "B1")); b2 = keys.get((pid, "B2")); m = keys.get((pid, "M"))
        pm = next((r["package_manager"] for r in pp if r["profile_id"] == pid), "")
        lines.append(f"| {pid.split('/')[1]} | {pm} | {s(b1/1000) if b1 else 'NA'} | {s(b2/1000) if b2 else 'NA'} | "
                     f"{s(m/1000) if m else 'NA'} | {s(b1/m,2) if b1 and m else 'NA'} | {s(b2/m,2) if b2 and m else 'NA'} |\n")
    lines.append("\n- M 的在线耗时与 B1/B2 基本同一量级，逐 profile 有快有慢；没有稳定、一致的额外加速。\n")
except Exception as exc:
    lines.append(f"\n（逐 profile 表生成失败：{exc}）\n")

# ---------------- amortization ----------------
lines.append("\n## 4. 预准备成本回收（amortization.csv）\n")
lines.append("| Baseline | Round k | Baseline cumulative (s) | CTDP cumulative (s) | CTDP faster? |\n")
lines.append("|---|---:|---:|---:|---|\n")
amort = summary["amortization"]
for b in ("B0", "B1", "B2"):
    rows = [r for r in amort if r["baseline"] == b]
    if not rows: continue
    for k in (0, 1, 2):
        br = next((r for r in rows if r["method"] == b and r["k_rounds"] == k), None)
        mr = next((r for r in rows if r["method"] == "M" and r["k_rounds"] == k), None)
        if not br or not mr: continue
        lines.append(f"| {b} | {k} | {s(br['cumulative_s'])} | {s(mr['cumulative_s'])} | {'是' if mr['cumulative_s'] <= br['cumulative_s'] else '否'} |\n")
lines.append("\n- 回收点明细：\n")
for b in ("B0", "B1", "B2"):
    rows = [r for r in amort if r["baseline"] == b]
    if not rows: continue
    be = None
    for k in (0, 1, 2):
        br = next((r for r in rows if r["method"] == b and r["k_rounds"] == k), None)
        mr = next((r for r in rows if r["method"] == "M" and r["k_rounds"] == k), None)
        if br and mr and mr["cumulative_s"] <= br["cumulative_s"]:
            be = k; break
    lines.append(f"  - 相对 {b}：{'第 ' + str(be) + ' 轮后回本' if be is not None else '实测范围内未回本'}。\n")

# ---------------- correctness ----------------
lines.append("\n## 5. 正确性\n")
lines.append(f"- 10 个 pilot profile 的安装结果：{corr['ready']}/{corr['total']} 条记录 `ready=true`。\n")
lines.append(f"- 依赖集合可比较的记录：{corr['deps_compared']} 条，和同 profile 的 B0 参考集合一致：{corr['matches']} 条。\n")
lines.append("- 依赖集合由 npm/pnpm/yarn/bun 的 list 输出解析为 `name@version` 集合；不同 PM 的物理布局差异不计入。\n")
lines.append(f"- CTDP 自带 validator（G1/G2，忽略 scripts）结果：success `{val.get('success')}`、external miss `{val.get('external_artifact_miss')}`、"
             f"native/system `{val.get('native_failure')}`、other `{val.get('other_failure')}`；它与本轮真实 install 是两套口径，不能合并。\n")
try:
    corr_rows = list(csv.DictReader(open(OUT / "correctness.csv")))
    mismatch = [r for r in corr_rows if r.get("matches_reference") == "False"]
    if mismatch:
        lines.append(f"- 依赖集合不一致：{len(mismatch)} 条；涉及 " + "、".join(sorted({r["profile_id"].split("/")[-1] for r in mismatch})) +
                     "。根因：该仓库提交了 `.npmrc` `package-lock=false`，即使复制了 canonical lock 也会被 npm 忽略；M 的本地 registry packument 不携带依赖元数据，"
                     "于是 `npm install` 只安装了顶层依赖。修复路径是强制 `package-lock=true` 或让本地 registry 返回完整 packument；本轮 A3 记 PARTIAL。\n")
    else:
        lines.append("- 依赖集合不一致：0 条（所有方法使用同一 canonical lock；按 `name@version` 集合比较）。\n")
except Exception:
    pass
if summary.get("outliers"):
    lines.append("- 第二轮离群点：" + "；".join(f"`{o['profile_id'].split('/')[-1]}` {o['method']} r1 {o['round1_ms']/1000:.1f}s → r2 {o['round2_ms']/1000:.1f}s" for o in summary["outliers"]) + "。主表保留原始值；解释 B2 第二轮时需扣除该抖动。\n")


# ---------------- dedup / A7 ----------------
lines.append("\n## 6. 去重、CAS 与跨 PM 共享\n")
lines.append(f"- 依赖引用 `{dedup['dependency_references']}`，唯一 immutable artifacts `{dedup['unique_artifacts']}`，"
             f"去重率 `{dedup['dedup_ratio']:.4f}`（按 artifact 字节计）。\n")
lines.append(f"- 跨 ≥2 种 PM 被引用的 artifact：`{dedup['cross_pm_artifacts']}` 个，约 `{gb(dedup['cross_pm_bytes'])}`。\n")
lines.append(f"- CAS integrity failures：`{dedup['integrity_failures'] if dedup['integrity_failures'] not in (None, [], 0) else 0}`；prefetch 下载 payload：`{gb(dedup['prefetch_downloaded_bytes'])}`。\n")
lines.append("- 跨 PM 实际消费核验：M 的本地 registry 请求日志按 profile 记录，见 `install_runs.jsonl` 的 `local_artifacts` 字段。\n")
try:
    ad = json.load(open(OUT / "artifact_dedup.json"))
    cross = {x["artifact_id"]: x for x in ad.get("cross_pm_examples", [])}
    example = None
    mrecs = [r for r in install_runs if r["method"] == "M"]
    for aid, meta in cross.items():
        pms = [r["package_manager"] for r in mrecs if aid in (r.get("local_artifacts") or [])]
        if len(set(pms)) >= 2:
            example = (aid, meta, sorted(set(pms))); break
    if example:
        aid, meta, pms = example
        lines.append(f"- 实际命中例子：`{meta.get('name')}@{meta.get('version')}`（{gb(meta.get('size_bytes'))}），"
                     f"被 M 的 {', '.join(pms)} 安装分别从本地 registry 获取，证明同一 CAS blob 被不同 PM 实际消费，而不是只存在于 manifest。\n")
    else:
        lines.append("- 本轮未能在 M 的逐任务请求日志中定位到同一 artifact 被两种 PM 实际消费的例子；跨 PM 共享只按 manifest 统计，A7 记为 PARTIAL。\n")
except Exception:
    pass

# ---------------- pilot conclusion ----------------
lines.append("\n## 7. Pilot 结论\n")
if all(k in main for k in ("B0", "B1", "B2", "M")):
    cs_speed = {r["baseline"]: r for r in summary.get("common_subset", {}).get("speedup", [])}
    def sp(b, key):
        return cs_speed.get(b, {}).get(key, speed.get(b, {}).get(key))
    lines.append(f"- **在线（不含一次性准备，共同子集）**：M 相对 B0 首轮 `{s(sp('B0','online_r1_speedup'),2)}×`、第二轮 `{s(sp('B0','online_r2_speedup'),2)}×`；"
                 f"相对 B1 `{s(sp('B1','online_r1_speedup'),2)}×` / `{s(sp('B1','online_r2_speedup'),2)}×`；"
                 f"相对 B2 `{s(sp('B2','online_r1_speedup'),2)}×` / `{s(sp('B2','online_r2_speedup'),2)}×`。"
                 f"第二轮 M 与 B1 基本持平；B2 第二轮被 gitbook 的 126 s 离群点抬高（剔除后约 150 s，M/B2≈1.0×），按逐 profile 对比 M 也不快于 B2。\n")
    lines.append(f"- **计入一次性准备**：M 的 `{s(main['M']['offline_prep_s']/60,1)} min` 预准备使其两轮总耗时是 B0 的 `{s(speed['B0']['total_2rounds_speedup'],2)}×`、"
                 f"B1 的 `{s(speed['B1']['total_2rounds_speedup'],2)}×`、B2 的 `{s(speed['B2']['total_2rounds_speedup'],2)}×`（小于 1 表示更慢）；"
                 f"两轮内未回本。\n")
    lines.append(f"- **存储/流量**：M 的 CAS + native cache 为 `{gb(main['M']['persistent_storage_bytes'])}`，是 B1/B2 的 `{s(speed['B1']['storage_ratio_M_over_baseline'],2)}×`；"
                 f"总公网 bytes 为 `{gb(main['M']['internet_bytes'])}`，高于 B1/B2（预取占 `{gb(dedup['prefetch_downloaded_bytes'])}`）。"
                 f"M 的在线段外网接近 0，但预准备段把流量前移了。\n")
    lines.append("- **本 pilot 的倾向性结论**：在这 10 个 profile、2 轮的规模上，CTDP 的在线安装速度与原生 PM 共享缓存 / 原生预准备基本同一量级，"
                 "没有稳定、可复核的额外在线优势；一次性预准备成本与 2.6× 的持久存储开销在实测两轮内未回本。"
                 "这是一个 **PARTIAL / 负向** 的 pilot 结果，不是对 64-profile Full 的结论。\n")
    lines.append("- **仍然成立的价值**：跨 PM 的 artifact 去重确实存在（见第 6 节），M 的在线外网流量接近 0；如果后续 workload 的重复度更高、"
                 "预准备可摊销到更多轮次，结论可能改变，需要用 Full 验证。\n")

# ---------------- answers ----------------
def speed_of(b, k):
    r = speed.get(b)
    return r and r.get(k)

lines.append("\n## 8. 对规范中六个问题的直接回答\n")
def ans(i, text):
    lines.append(f"\n**{i}. {text}**\n")

b0r1 = speed_of("B0", "online_r1_speedup"); b0r2 = speed_of("B0", "online_r2_speedup")
b1r1 = speed_of("B1", "online_r1_speedup"); b1r2 = speed_of("B1", "online_r2_speedup")
b2r1 = speed_of("B2", "online_r1_speedup"); b2r2 = speed_of("B2", "online_r2_speedup")
lines.append(f"\n**1. CTDP 相比 Fresh Install 的真实在线时间加速是多少？首轮/第二轮各多少？**\n\n"
             f"本轮 pilot（共同子集 9 profiles）：首轮 `{s(sp('B0','online_r1_speedup'),2)}×`，第二轮 `{s(sp('B0','online_r2_speedup'),2)}×`；"
             f"全 10 profiles 为 `{s(b0r1,2)}×` / `{s(b0r2,2)}×`。\n")
lines.append(f"\n**2. CTDP 相比 Native PM Cache 和 Native PM Prewarm 还能额外加速多少？**\n\n"
             f"共同子集：相对 B1 首轮 `{s(sp('B1','online_r1_speedup'),2)}×`、第二轮 `{s(sp('B1','online_r2_speedup'),2)}×`；"
             f"相对 B2 首轮 `{s(sp('B2','online_r1_speedup'),2)}×`、第二轮 `{s(sp('B2','online_r2_speedup'),2)}×`（B2 r2 被 gitbook 126 s 离群点抬高；剔除后约 1.0×）。\n"
             f"按 PM 的 P50 对比见 Table 2；本轮样本只有 10 个 profile，PM 级差异只能作为方向性证据。\n")
lines.append(f"\n**3. CTDP 一次性预准备用了多久？计入成本后总流程是否加速？实际几轮回本？**\n\n"
             f"CTDP offline prep 实测 `{s(main['M']['offline_prep_s']/60,1)} min`（discover/resolve/normalize/aggregate/prefetch/warm-cache/validate 之和）。"
             f"计入后两轮总耗时相对 B0 `{s(speed['B0']['total_2rounds_speedup'],2)}×`、相对 B1 `{s(speed['B1']['total_2rounds_speedup'],2)}×`、"
             f"相对 B2 `{s(speed['B2']['total_2rounds_speedup'],2)}×`；回收点见第 4 节。\n")
lines.append(f"\n**4. 公网流量和实际总磁盘占用分别减少/增加多少？是否存在跨 PM 原生缓存副本或未覆盖的 lifecycle 下载？**\n\n"
             f"流量（总 bytes，含一次性预准备）：M 相对 B0 增加 `{abs(speed['B0']['internet_reduction_pct']):.1f}%`、相对 B1 增加 `{abs(speed['B1']['internet_reduction_pct']):.1f}%`、相对 B2 增加 `{abs(speed['B2']['internet_reduction_pct']):.1f}%`。"
             f"存储：M 的 CAS + native cache 合计 `{gb(main['M']['persistent_storage_bytes'])}`，是 B1 的 `{s(speed['B1']['storage_ratio_M_over_baseline'],2)}×`。"
             f"CTDP 的 native cache 按 PM 版本分开（本机实测 7 个 manager 记录，pnpm 和 Yarn Berry 4.10.3 为 partial），因此**跨 PM 原生缓存副本确实存在**；"
             f"lifecycle 额外下载在 M 的 external 流量中单独保留，本轮存在（如 emotion 的 155 MB）。\n")
lines.append(f"\n**5. 64 个 profile 有多少完整验证成功？哪些失败、为什么？**\n\n"
             f"本轮只执行 10 个代表 profile（Pilot）；10 个 profile 的四方法 ready 均为 10/10，但 ws 的 M 依赖集合只装到 10/267（见第 5 节），不能算语义等价；"
             f"CTDP validator 的 6 success / 1 external miss / 1 native failure / 2 other 只覆盖 G1/G2 语义，且与真实 install 口径不同。"
             f"Full 的 64 profile 未执行，不能给出 64 个的完成率。\n")
lines.append(f"\n**6. 是否满足 A1–A9？**\n\n" + "\n".join([
    "| 编号 | 状态 | 说明 |", "|---|---|---|",
    "| A1 输入覆盖 | PARTIAL | 10/64 profiles 已归档并尝试；全部 root、commit、PM 来源已记录 |",
    "| A2 对照完整 | PARTIAL | B0/B1/B2/M 均真实 install；仅 10 个 profile、1 次独立运行 |",
    "| A3 正确性 | PARTIAL | 10 个 pilot 中 9 个依赖集合与 B0 一致；ws 的 M 因 `.npmrc package-lock=false` + 本地 registry 缺依赖元数据而只装顶层依赖；64 profile 未覆盖 |",
    "| A4 缓存隔离 | PASS（pilot） | B0 每任务空缓存并删除；B1/B2/M 缓存目录独立；无 node_modules 复用 |",
    "| A5 真实测量 | PASS（pilot） | 原始 install_runs/preparation_runs/network/storage 可追溯；下载时间未拆分处标 NA |",
    "| A6 重复性 | NOT RUN | Full 的 2 轮 × 3 次独立运行未执行 |",
    "| A7 CAS 机制 | PARTIAL | 跨 PM artifact 去重与本地 registry 消费已统计；未能在逐任务日志中定位同一 artifact 被两种 PM 实际消费的例子；integrity=0 |",
    "| A8 费用回收 | PARTIAL | pilot 内给出回收点；Full 规模未验证 |",
    "| A9 结果可复现 | PARTIAL | 表格可由原始 JSONL/CSV 重算；代码/命令已固定；pilot 可复现 |",
]))
lines.append("\n**总体：PARTIAL。** Pilot 的工程/实验验收基本成立，研究结论只能限定在 10 个 pilot profile 与 2 轮范围内；"
             "Full（64 profile × 3 独立运行）未运行，因此不能对 64 个 profile 或生产 workload 下结论。\n")

# ---------------- scope ----------------
lines.append("\n## 9. 适用范围与限制\n")
lines.append("- 10 个代表 profile：npm（axios/dayjs/ws/audiobookshelf）、pnpm（qiankun）、Yarn Classic（redux-saga）、"
             "Yarn Berry（emotion 3.2.3 / pdfkit 4.10.3）、Bun（gitbook / OpenCut）。\n")
lines.append("- 单 worker、串行安装；没有验证并发下的 I/O 竞争。\n")
lines.append("- 安装命令来自 CTDP inventory 的 SWE-smith 原始 install 命令；未额外执行应用全量测试。\n")
lines.append("- `download_ms` 无法从 PM 日志中可靠拆出，记录为 NA；外网字节由 HTTP 代理 wire bytes 提供。\n")
lines.append("- CTDP 的 prefetch/warm-cache/validate 统计包含本机其他负载造成的 host RX 噪声；install 阶段的流量来自 HTTP 代理 wire bytes，口径更干净。\n")
lines.append("- pnpm 和 Yarn Berry 4.10.3 的 CTDP native cache 为 `partial`，M 对这两个 PM 使用空的 native cache + 本地 registry；这是 CTDP 实现层面的真实发现。\n")
lines.append("- 未执行 B3（Verdaccio 等普通 registry proxy），因此不能区分“统一 CAS 去重”与“通用 registry 缓存”的增量价值。\n")

(OUT / "final_report.md").write_text("".join(lines))
(OUT / "pilot_summary.md").write_text("".join(lines[:40]))
print("report written", OUT / "final_report.md")
