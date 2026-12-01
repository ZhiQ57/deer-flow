"""DeerFlow 查询标签声明工具。"""

from __future__ import annotations

from datetime import date
from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field

__all__ = ["QueryIntentLabels", "publish_query_labels_tool"]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# 查询类型
QueryType = Literal[
    "明细查询",
    "单值统计",
    "分组统计",
    "趋势分析",
    "对比分析",
    "排名分析",
    "分布分析",
    "交叉分析",
]

# 时间范围
TimeGranularity = Literal["日", "周", "月", "季度", "年"]

# 预期结果
ResultFormat = Literal[
    "文字回答",
    "数据表格",
    "柱状图",
    "折线图",
    "饼图",
]

# 标签发布后的执行方式
NextStep = Literal["wait_for_user", "auto_continue"]


class QueryTimeCondition(_StrictModel):
    """时间筛选条件。"""

    start_date: date | None = Field(default=None, description="开始日期（包含当天），格式 YYYY-MM-DD")
    end_date: date | None = Field(default=None, description="结束日期（包含当天），格式 YYYY-MM-DD")
    time_basis: str | None = Field(default=None, description="时间口径，例如取卵日期、移植日期、治疗周期创建日期")
    granularity: TimeGranularity | None = Field(default=None, description="时间统计粒度")


class QueryFilters(_StrictModel):
    """查询筛选条件。"""

    conditions: list[str] = Field(default_factory=list, description="业务筛选条件，例如治疗类型=IVF、状态=已完成")
    time: QueryTimeCondition = Field(default_factory=QueryTimeCondition, description="时间范围、时间口径及时间粒度")
    sort_by: list[str] = Field(default_factory=list, description="排序条件，例如治疗周期数降序")
    limit: int | None = Field(default=None, ge=1, description="结果数量限制，例如 Top 10")


class QueryPresentation(_StrictModel):
    """预期呈现方式。"""

    fields: list[str] = Field(default_factory=list, description="结果字段，例如患者编号、年龄、治疗日期，主要用于明细查询")
    result_formats: list[ResultFormat] = Field(default_factory=list, description="结果展示形式，例如数据表格、柱状图、折线图")


class QueryIntentLabels(_StrictModel):
    """用户报表查询的完整意图标签。"""

    query_title: str = Field(min_length=1, max_length=100, description="查询主题：本次查询的简短标题")
    query_objects: list[str] = Field(default_factory=list, description="查询对象：患者、治疗周期、胚胎、手术记录等")
    query_type: QueryType | None = Field(default=None, description="查询类型：明细查询、单值统计、分组统计、趋势分析、对比分析、排名分析、分布分析、交叉分析")
    business_metrics: list[str] = Field(default_factory=list, description="业务指标：患者数量、治疗周期数、妊娠率等")
    analysis_dimensions: list[str] = Field(default_factory=list, description="分析维度：月份、医生、科室、治疗类型等")
    filters: QueryFilters = Field(default_factory=QueryFilters, description="筛选条件：业务条件、时间条件、排序条件及数量限制")
    presentation: QueryPresentation = Field(default_factory=QueryPresentation, description="预期呈现：字段分布及结果展示形式")


@tool("publish_intent_labels", parse_docstring=True)
def publish_query_labels_tool(
    labels: QueryIntentLabels,
    next_step: NextStep,
    summary: str | None = None,
) -> str:
    """该工具发布用户当前问题的意图标签.

    目的：将用户的自然语言报表需求解析为标准化的七类意图标签，帮助用户确认查询主题、业务对象、统计方式、指标、分析维度、筛选条件及预期结果形式。

    何时使用：
        1. 用户提出新的数据查询或报表统计需求时。
        2. 用户修改查询对象、指标、分析维度或筛选条件时。
        3. 用户补充查询条件，导致原有意图标签发生变化时。
        4. 用户发送意图标签修改请求时，按修改要求重新发布完整标签。

    发布前先按任务工作流检索并核验业务定义；只展示或修改标签、或当前对话已有同一需求的检索结果时，直接发布。

    注意:
        1. 必须根据当前对话上下文识别完整的七类标签。
        2. 不得将未明确的业务条件、时间口径或统计指标编造为已确认信息。
        3. 未明确的列表字段使用空列表，未明确的可选字段使用 null。
        4. 查询类型必须从规定的类型中选择。
        5. 明细查询应重点识别预期返回字段。
        6. 统计分析应重点识别业务指标和分析维度。
        7. 时间条件必须区分时间范围、时间口径和时间粒度。
        8. 用户修改需求后，应重新发布完整标签，而非仅发布变化部分。
        9. 意图歧义澄清使用宿主的 ask_clarification 工具，不要因为发布标签而强制发起澄清。

    Args:
        labels: 当前完整的七类标签对象（非数组），未知列表填 []，未知可选字段填 null。
        next_step: 发布标签后的流程。wait_for_user=展示标签后结束本回合，等待用户任意下一条输入；auto_continue=展示标签后由模型自动执行下一步。只控制后续流程，不表示审批或权限选择，也不要求用户确认。
        summary: [可选]中文意图摘要，向用户解释系统当前如何理解问题.

    Returns:
        发布状态 ok、下一步 next_step 和简短状态说明 message；结构化标签通过 artifact 提供。
    """
    return "Query labels are processed by middleware."
