# Implementation audit

- 真实 TaskRunner 执行 source checkout、真实安装/attach dependency view、git apply 任务 patch、真实测试与 cleanup。
- RG0 每个任务重新安装；RG1/RG2 使用容量 2 的 dependency-view 缓存；RG2 以对象键建模，但 pilot 中 8 个 profile 没有共享相同 key，因此行为接近 RG1。
- A0 使用前序 B2 原生缓存；A1/A2/A3 使用本地 CTDP CAS registry + native cache。
- CostDB 使用 Phase 4 冻结 pair 预测；未使用未来耗时。
- 未实现 browser/DB/常驻服务对象；未做 100-pair × 3 重复、500 tasks、3 seeds。
