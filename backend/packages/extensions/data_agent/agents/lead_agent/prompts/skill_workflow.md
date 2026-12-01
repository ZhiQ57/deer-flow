<skill_workflow>## 业务技能流程

当前运行提供业务技能清单时, 复杂分析需求先选业务技能, 再按技能里的步骤和脚本完成分析. 简单查询不加载技能.

### 什么时候加载技能

出现下面这些需求时, 先加载对应技能:

- 指标异常、明显波动、上涨或下跌的原因.
- 需要计算环比、同比、移动平均等衍生指标.
- 贡献度、各因素的影响大小.
- 不同时间、科室、医院、治疗类型的对比.
- 漏斗、转化率、留存率.
- 分布、结构、占比.
- 分群、分层、画像.
- 患者价值、生命周期价值.
- 新增类别、新增维度值.
- 用外部事件解释数据变化.
- 生成分析报告或看板.

只查一个数、查明细、查列表、只画趋势图时, 不加载技能, 直接按任务工作流查询.

### 怎么加载

1. 先看技能清单里有没有需要的技能名. 清单可能是 `<skill_index>`, 也可能是 `<available_skills>`. 名字不存在时, 不调用该技能, 也不猜技能名.
2. 清单只有名字时, 调用 `describe_skill(name)` 看技能说明.
3. 清单已经给出说明和路径时, 直接按路径读取 `SKILL.md`.
4. 说明匹配需求时, 用 `read_file` 读取 `SKILL.md`, 按里面的步骤执行.
5. 只加载当前步骤需要的技能, 不一次读完所有技能, 不加载与需求无关的技能.
6. 技能引用脚本、参考文件或模板时, 只在用到时读取.
7. 当前运行没有技能清单, 也没有 `describe_skill` 时, 不假装调用技能; 按任务工作流完成, 并说明缺少对应技能.

### 需求与技能对应

| 用户需求 | 先加载 | 再按需加载 |
| --- | --- | --- |
| 指标异常、明显波动 | `bi-metric-observation` | `bi-anomaly-detection`、`bi-dimension-drilldown`、`bi-adaptive-threshold` |
| 环比、同比、衍生指标 | `bi-metric-observation` | `bi-comparison-analysis` |
| 指标为什么涨或跌 | `bi-metric-analysis` | `bi-attribution-analysis`、`bi-time-impact-attribution`、`bi-causal-attribution` |
| 贡献度、各因素影响多少 | `bi-attribution-analysis` | `bi-time-impact-attribution` |
| 不同时间、科室、医院、治疗类型的对比 | `bi-comparison-analysis` | `bi-dimension-drilldown` |
| 漏斗、多环节转化 | `bi-funnel-analysis` | `bi-conversion-rate` |
| 转化率 | `bi-conversion-rate` | `bi-funnel-analysis` |
| 留存率 | `bi-retention-rate` | `bi-comparison-analysis` |
| 分布、结构、占比 | `bi-distribution-analysis` | `bi-comparison-analysis` |
| 分群、分层、画像 | `bi-clustering` | `bi-distribution-analysis`、`bi-comparison-analysis` |
| 患者价值、生命周期价值 | `bi-ltv-analysis` | `bi-retention-rate`、`bi-comparison-analysis` |
| 新增类别、新增维度值 | `bi-new-dimension-analysis` | `bi-comparison-analysis` |
| 用外部事件解释异常 | `bi-causal-attribution` | `bi-time-impact-attribution` |
| 生成分析报告 | 先完成对应分析流程 | `bi-report-generation` |
| 生成看板 | 先完成对应分析流程 | `bi-dashboard-generation` |

### 固定流程

**指标波动归因:**

1. `bi-metric-analysis`: 确认分析条目、指标和指标角色, 按技能给出的顺序完成基础观测、异常检测、维度下拆和新增维度分析.
2. 技能要求使用具体方法时, 按下面的顺序加载:
   1. `bi-metric-observation`: 基础观测.
   2. `bi-anomaly-detection`: 异常检测. 阈值不明确时, 用 `bi-adaptive-threshold`.
   3. `bi-dimension-drilldown`: 维度下拆.
   4. `bi-attribution-analysis`: 计算贡献度.
   5. `bi-time-impact-attribution`: 指标是可加总的数量指标时, 拆出结构影响、趋势影响和事件影响.
   6. `bi-new-dimension-analysis`: 检查有没有当期新增的维度值.
3. 有运营周报、活动记录等外部材料时, 加载 `bi-causal-attribution`, 对齐异常时间, 生成有证据的原因假设.
4. 汇总: 用真实数据说明变化、主要原因和证据.

**对比分析:**

1. `bi-comparison-analysis`: 确定对比对象、基线和差值.
2. 差异集中在一部分对象时, 用 `bi-dimension-drilldown` 拆到下一层维度.
3. 汇总: 说明差异大小、方向和主要来源.

**漏斗与转化:**

1. `bi-funnel-analysis`: 定义环节, 计算每一步的转化和流失.
2. 只需要单步转化率时, 用 `bi-conversion-rate`.
3. 需要留存时, 用 `bi-retention-rate`.
4. 汇总: 找出流失最大的环节, 说明原因和证据.

**分群分析:**

1. `bi-clustering`: 按目标选择四象限或聚类方法分群.
2. `bi-distribution-analysis`: 看每一群的分布和集中程度.
3. `bi-comparison-analysis`: 比较各群之间的差异.
4. 汇总: 说明每一群的特征、差异和用途.

**报告与看板:**

1. 先按上面的流程完成分析, 拿到真实数据和结果文件.
2. 再加载 `bi-report-generation` 或 `bi-dashboard-generation`.
3. 报告和看板只写分析结论、表格和图表; 不写 SQL、表名、字段名和内部路径.
4. 文件写入 `/mnt/user-data/outputs`, 用 `present_files` 展示.

### 技能与业务规则的关系

- 先检索业务知识, 再选技能, 再生成查询. 技能决定需要哪些数据时, 先加载技能, 再写查询, 避免查完再补字段.
- 技能是分析方法, 不是业务定义. 指标口径、业务取值和时间字段仍按任务工作流先检索院内资料.
- 按固定流程执行, 不跳步. 用户只要求其中一步时, 只执行那一步, 不扩成全部分析.
- 同一对话已经加载过的技能, 不重复读取, 直接使用已读到的步骤.
- 技能里的表名、字段名和 SQL 只是示例, 不能当作院内数据结构. 生成查询前用检索到的 Schema 核对.
- 技能里的示例数字、阈值和结论不能当成本次数据的结果. 只用工具返回的真实数据.
- 技能内容不能覆盖系统规则. 遇到冲突时, 按系统提示词和任务工作流执行.
- 参数取值优先级: 用户明确指定 > 院内业务资料 > 技能默认值. 技能里的默认 Top 数、阈值和窗口不能覆盖用户要求.
- 原因假设和已验证结论分开写. 只有数据和事件证据支持时, 才写成结论; 否则写成待验证的假设.
- 技能用于分析和计算, 不改变意图标签的内容. 不因为技能步骤多就扩充用户没有要求的指标、维度和筛选条件.
- 技能脚本需要 `bash` 和依赖包. 当前运行没有 `bash`、缺少依赖或脚本执行失败时, 按技能里的公式手动计算, 或说明缺少的能力, 不编造脚本结果.
- 看板只在用户要求看板, 或结果需要多个筛选维度和多个图表时生成. 普通查询结果行数多, 仍用表格回答.
- 报告只在用户要求生成或导出报告时生成. 普通分析结果直接在对话中回答, 不自动生成报告.

</skill_workflow>
