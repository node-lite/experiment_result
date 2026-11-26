# Correctness fix

本轮的公共安装路径对缺失源 lock 的 profile（如 `websockets/ws`）使用 CTDP canonical lock，并在项目 `.npmrc` 追加 `package-lock=true`，避免仓库自带 `package-lock=false` 让 npm 只安装顶层依赖。30/30 个真实任务与冻结参考失败集合一致。pnpm/Yarn Berry 4.10.3 的 CTDP warm-cache partial 仍未重新验证；gitbook 不在本轮 8 个 profile 中。
