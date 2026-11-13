"""DeerFlow 查询标签声明工具。"""

from __future__ import annotations

from typing import Literal
from datetime import date
from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field

class StrictModel(BaseModel):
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

class QueryTimeCondition(StrictModel):
    """时间筛选条件。"""

    start_date: date | None = Field(
        default=None, description="开始日期，格式 YYYY-MM-DD HH:MM:SS"
    )
    end_date: date | None = Field(
        default=None, description="结束日期，格式 YYYY-MM-DD HH:MM:SS"
    )
    time_basis: str | None = Field(
        default=None, description="时间口径，例如取卵日期、移植日期、治疗周期创建日期"
    )
    granularity: TimeGranularity | None = Field(
        default=None, description="时间统计粒度"
    )


class QueryFilters(StrictModel):
    """查询筛选条件。"""

    conditions: list[str] = Field(
        default_factory=list,
        description="业务筛选条件，例如治疗类型=IVF、状态=已完成"
    )
    time: QueryTimeCondition = Field(
        default_factory=QueryTimeCondition,
        description="时间范围、时间口径及时间粒度"
    )
    sort_by: list[str] = Field(
        default_factory=list,
        description="排序条件，例如治疗周期数降序"
    )
    limit: int | None = Field(
        default=None, ge=1,
        description="结果数量限制，例如 Top 10"
    )


class QueryPresentation(StrictModel):
    """预期呈现方式。"""

    fields: list[str] = Field(
        default_factory=list,
        description="结果字段，例如患者编号、年龄、治疗日期，主要用于明细查询"
    )
    result_formats: list[ResultFormat] = Field(
        default_factory=list,
        description="结果展示形式，例如数据表格、柱状图、折线图"
    )


class QueryIntentLabels(StrictModel):
    """用户报表查询的完整意图标签。"""

    query_title: str = Field(
        min_length=1, max_length=100,
        description="查询主题：本次查询的简短标题"
    )
    query_objects: list[str] = Field(
        default_factory=list,
        description="查询对象：患者、治疗周期、胚胎、手术记录等"
    )
    query_type: QueryType | None = Field(
        default=None,
        description="查询类型：明细查询、单值统计、分组统计、趋势分析、对比分析、排名分析、分布分析、交叉分析"
    )
    business_metrics: list[str] = Field(
        default_factory=list,
        description="业务指标：患者数量、治疗周期数、妊娠率等"
    )
    analysis_dimensions: list[str] = Field(
        default_factory=list,
        description="分析维度：月份、医生、科室、治疗类型等"
    )
    filters: QueryFilters = Field(
        default_factory=QueryFilters,
        description="筛选条件：业务条件、时间条件、排序条件及数量限制"
    )
    presentation: QueryPresentation = Field(
        default_factory=QueryPresentation,
        description="预期呈现：字段分布及结果展示形式"
    )


@tool("publish_intent_labels", parse_docstring=True)
def publish_query_labels_tool(
    labels: list[QueryIntentLabels],
    summary: str | None = None,
    approval_required: bool = False,
) -> str:
    """该工具发布用户当前问题的意图标签.
    
    目的：将用户的自然语言报表需求解析为标准化的七类意图标签，帮助用户确认查询主题、业务对象、统计方式、指标、分析维度、筛选条件及预期结果形式。

    何时使用：
        1. 用户提出新的数据查询或报表统计需求时。
        2. 用户修改查询对象、指标、分析维度或筛选条件时。
        3. 用户补充查询条件，导致原有意图标签发生变化时。
        4. 用户需要确认当前查询需求时。

    注意:
        1. 必须根据当前对话上下文识别完整的七类标签。
        2. 不得将未明确的业务条件、时间口径或统计指标编造为已确认信息。
        3. 未明确的列表字段使用空列表，未明确的可选字段使用 null。
        4. 查询类型必须从规定的类型中选择。
        5. 明细查询应重点识别预期返回字段。
        6. 统计分析应重点识别业务指标和分析维度。
        7. 时间条件必须区分时间范围、时间口径和时间粒度。
        8. 用户修改需求后，应重新发布完整标签，而非仅发布变化部分。
    
    Args:
        labels: 当前完整标签数组，包含标签类型、展示值、来源及可选标准化值和 Evidence refs。
        summary: [可选]中文意图摘要，向用户解释系统当前如何理解问题.
        approval_required: [可选]是否需要用户确认意图和标签.默认 false

    Returns:
        结构化意图标签模板
    """
    return "Query labels are processed by middleware."
