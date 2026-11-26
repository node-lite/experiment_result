# Historical audit

上次 ctdp_only Pilot（10 profiles/2 rounds/1 run）数据：B0 461.2 s，B1 374.9 s，B2 670.1 s，M 1138.7 s；CTDP offline prep 839.3 s，包含 prefetch 403.7 / warm-cache 285.4 / validate 111.6；ws 曾被 `.npmrc package-lock=false` 导致只装 10/267 个依赖。本轮不把这些数字当新主表，只用于定位流水线问题。
