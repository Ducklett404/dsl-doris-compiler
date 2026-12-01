# 项目优化清单验收结果

状态：`PASS_OFFLINE_REAL_NOT_RUN`。正式验收：`NOT_RUN`。

| 阶段 | 状态 | 证据 |
|---|---|---|
| portable-fields | PASS | portable-fields-attempt-001 |
| portable-combinations | PASS | portable-combinations-attempt-001 |
| portable-rank-combinations | PASS | portable-rank-combinations-attempt-001 |
| compiler-performance | PASS | compiler-performance-attempt-001 |
| sources | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| native-numeric-comparisons | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| native-ma-precision | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| native-rsi-precision | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| native-fields | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| native-combinations | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| native-rank-combinations | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| raw-official-field-matrix-precheck | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| raw-official-combinations-precheck | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| raw-official-rank-combinations-precheck | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-field-matrix | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-field-verification | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-combinations | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-combination-explanations | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-rank-combinations | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-rank-explanations | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-field-matrix-timings | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-combinations-timings | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| official-rank-combinations-timings | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| resource-stability | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| strict-gates | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |
| formal-gate | NOT_RUN | Run explicitly with --with-doris and the immutable raw sources |

NOT_RUN 不计为通过。项目内部参考一致性不替代外部盲测；BLOCKED 不等于准确率 0%。

raw-*-precheck 为完整矩阵单轮语义预检，不纳入每例至少 30 次的性能样本。

代码：`d9bcd83077e7b9b8cd072d995fb8acaff80e58d4`；工作树有改动：`True`。
源码 SHA256：`ee23fbd6a986878f49dafc32cd9b18e1ec3a7fe9ee6c027cbd2aefdf4ef657c0`。
JAR SHA256：`de7b38388af9ebb0158e41e17963bb1e07dfaa7693cdec2983f4b1a9e602ba98`。
