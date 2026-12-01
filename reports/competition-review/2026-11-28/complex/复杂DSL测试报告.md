# 复杂选股 DSL 的真实行情差分测试

**2026 年 11 月 28 日 · 48/48 条查询的完整证券名单与顺序均和独立预期一致。**

本批设计了 **16 种复合筛选规则**，每种在三个日期与市场场景各执行一次。40 条查询返回了证券，8 条的预期和实际都为空。与历史 67 条真实 Doris 矩阵及此前 345 条便携矩阵逐条比较，本批没有重复的 DSL 文本。该批实际执行引擎为 **DuckDB 1.4.3**，使用当前 JAR 生成的 Doris SQL 和官方原始行情参考库，原生 Doris 复测仍待完成。[输入矩阵](run-01/matrix.json) · [逐项判定](run-01/summary.json)

## 一个多阶段选股结果

在 2026-04-14 的沪、深、京证券中，先检查最近 20 条观察内是否至少有 6 次“5 日收盘均线大于 10 元”，同时要求当日收盘价不低于对标证券 600000 的收盘价。在剩余候选内按收盘价升序做密集排名，保留前 12 个价格档位，最多返回 9 只。实际返回 **9 只**，前三只为 600000、600483、002123。预期名单由 Python 从原始观测逐股计算，包含同价档位和最终排序。[DSL、绑定参数、实际 SQL 与两份完整名单](run-01/2026-04-14-frequency-ma-rank.json)

## 空值也有可验证的业务效果

在同一天，将收盘价与不存在的对标证券比较，得到未知值。用 OR 接上“收盘价高于 5 日均线且资金净流出”，能保留另一分支为真的 **1569 只证券**。改用 AND 后返回 **0 只**。这两个结果分别和原始数据独立复算一致。[OR 用例](run-01/2026-04-14-lookup-null-fallback.json) · [AND 用例](run-01/2026-04-14-lookup-null-conjunction.json)

## 逐组效果

每个数字是实际返回的证券数，点击可查完整用例。表内“日”均指该证券的实际行情观察记录，排名后截取的上限以每条 DSL 为准。

| 规则 | 2018-08-20 沪市 | 2025-01-02 深市 | 2026-04-14 沪深京 |
|---|---:|---:|---:|
| 短均线高于长均线，并满足资金或收涨条件 | [251](run-01/2018-08-20-ma-crossover-flow.json) | [240](run-01/2025-01-02-ma-crossover-flow.json) | [2612](run-01/2026-04-14-ma-crossover-flow.json) |
| 7 条观察内的价格位置、当日收涨及成交量 | [106](run-01/2018-08-20-price-position-volume.json) | [174](run-01/2025-01-02-price-position-volume.json) | [2062](run-01/2026-04-14-price-position-volume.json) |
| 9 条观察内创新高后下穿，或创新低后上穿 | [86](run-01/2018-08-20-extreme-reversal.json) | [47](run-01/2025-01-02-extreme-reversal.json) | [282](run-01/2026-04-14-extreme-reversal.json) |
| RSI、当日收盘与 5 日均线、资金同时筛选 | [0](run-01/2018-08-20-rsi-ma-turn.json) | [143](run-01/2025-01-02-rsi-ma-turn.json) | [1573](run-01/2026-04-14-rsi-ma-turn.json) |
| 开收盘价求和、对标证券价格及成交量 | [368](run-01/2018-08-20-sum-price-and-lookup.json) | [1166](run-01/2025-01-02-sum-price-and-lookup.json) | [2953](run-01/2026-04-14-sum-price-and-lookup.json) |
| 缺失对标证券，用 OR 连接另一组条件 | [0](run-01/2018-08-20-lookup-null-fallback.json) | [116](run-01/2025-01-02-lookup-null-fallback.json) | [1569](run-01/2026-04-14-lookup-null-fallback.json) |
| 缺失对标证券，用 AND 连接另一组条件 | [0](run-01/2018-08-20-lookup-null-conjunction.json) | [0](run-01/2025-01-02-lookup-null-conjunction.json) | [0](run-01/2026-04-14-lookup-null-conjunction.json) |
| 连续放量，并创新高或出现资金净流入 | [63](run-01/2018-08-20-consecutive-breakout.json) | [816](run-01/2025-01-02-consecutive-breakout.json) | [2922](run-01/2026-04-14-consecutive-breakout.json) |
| 资金恰好连续两次净流入，按成交量排名并截取 | [0](run-01/2018-08-20-exact-flow-streak-rank.json) | [11](run-01/2025-01-02-exact-flow-streak-rank.json) | [11](run-01/2026-04-14-exact-flow-streak-rank.json) |
| 计数窗口内均线达标，与对标股比较后排名 | [9](run-01/2018-08-20-frequency-ma-rank.json) | [9](run-01/2025-01-02-frequency-ma-rank.json) | [9](run-01/2026-04-14-frequency-ma-rank.json) |
| 资金净流出恰好七次，并满足上穿或 RSI 条件 | [0](run-01/2018-08-20-exact-frequency-cross.json) | [9](run-01/2025-01-02-exact-frequency-cross.json) | [102](run-01/2026-04-14-exact-frequency-cross.json) |
| RSI 与价格位置或资金组合，按资金排名 | [0](run-01/2018-08-20-rsi-position-funds-rank.json) | [13](run-01/2025-01-02-rsi-position-funds-rank.json) | [13](run-01/2026-04-14-rsi-position-funds-rank.json) |
| 价格及成交量初筛，交叉约束价格和成交量两个排名 | [19](run-01/2018-08-20-two-ranks-after-price-filter.json) | [19](run-01/2025-01-02-two-ranks-after-price-filter.json) | [7](run-01/2026-04-14-two-ranks-after-price-filter.json) |
| 对标股价格、资金或成交量初筛，再按成交量排名 | [17](run-01/2018-08-20-lookup-flow-volume-rank.json) | [17](run-01/2025-01-02-lookup-flow-volume-rank.json) | [17](run-01/2026-04-14-lookup-flow-volume-rank.json) |
| 收盘价位于两条均线之间，叠加 RSI 后按价格排名 | [15](run-01/2018-08-20-interval-and-rsi-rank.json) | [15](run-01/2025-01-02-interval-and-rsi-rank.json) | [15](run-01/2026-04-14-interval-and-rsi-rank.json) |
| 两条资金或交叉分支先筛选，再按价格排名 | [10](run-01/2018-08-20-funds-or-cross_then-price-rank.json) | [10](run-01/2025-01-02-funds-or-cross_then-price-rank.json) | [10](run-01/2026-04-14-funds-or-cross_then-price-rank.json) |

## 数据、执行和判定

1. 以三份原始 CSV 的导入记录和文件清单确认数据来源。启动测试时重新计算只读参考库 SHA-256，并与构建报告比对；汇总中另存被测 JAR 与快照身份。[参考库构建记录](raw-reference-build.json) · [原始文件清单](../../../../data/doris/snapshots/stock-20060104-20260414-v1/manifest.json)
2. 独立预期由 Python 从原始字段按证券、交易日、缺失值和单位计算指标，再应用三值逻辑、候选集排名、稳定排序和截取。计算预期时不读取生成的 SQL 或历史返回名单。[原始指标与表达式](../../../../scripts/doris/project_matrix_reference.py) · [候选集与排序规则](../../../../scripts/doris/project_rank_reference.py)
3. 逐条调用 JAR 的正式入口 `compile-stock-slot-sql`，保存 DSL、原始 SQL、绑定值和实际执行的 SQL。在内存 DuckDB 中加载相同日期的全部有行情证券和最近 28 条实际观察，包含 NULL 和停牌间隔。所测规则的最大依赖是 20 条计数观察各自计算 5 日均线，需要 24 条。使用项目既有的语义视图和小数适配规则，全部返回行按顺序严格比较。[执行脚本](run.py) · [便携小数适配](../../../../scripts/doris/project_portable_decimal.py)
4. 相等才记 PASS。SQL 编译或执行异常记 ERROR，少选、多选或次序不同记 MISMATCH；逐例文件保存完整预期和实际返回。该批评估有界窗口和复合筛选的结果正确性，不给出全历史扫描性能、比赛总体准确率或当前 JAR 的原生 Doris 结论。

## 复跑

在仓库根目录使用安装项目自测依赖的 Python。将命令中的路径替换为已按原始 CSV 构建的只读参考库、对应构建报告和新的输出目录。[参考库构建方法](../../../../docs/independent-reference-duckdb.md)

```sh
python3 reports/competition-review/2026-11-28/complex/run.py \
  --database /path/to/raw.duckdb \
  --build-report /path/to/build/reference-build.json \
  --out target/complex-dsl-recheck
```
