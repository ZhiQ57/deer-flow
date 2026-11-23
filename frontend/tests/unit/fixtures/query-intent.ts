import {
  type QueryIntentArtifact,
  type QueryIntentLabels,
} from "@/core/messages/data-agent";

export function queryIntentArtifact(): QueryIntentArtifact & {
  labels: QueryIntentLabels;
} {
  return {
    intent: "COS统计",
    summary: "统计2026年1月IVF/ICSI-ET相关COS业务指标",
    labels: {
      query_title: "COS统计",
      query_objects: ["患者", "治疗周期"],
      query_type: "分组统计",
      business_metrics: ["可移植冷冻", "可移植新鲜", "移植周期数"],
      analysis_dimensions: ["月份", "手术类型"],
      filters: {
        conditions: ["治疗类型=IVF", "状态=已完成"],
        time: {
          start_date: "2026-01-01",
          end_date: "2026-01-31",
          time_basis: "治疗周期创建日期",
          granularity: "月",
        },
        sort_by: ["移植周期数降序"],
        limit: 10,
      },
      presentation: {
        fields: ["可移植冷冻", "可移植新鲜", "移植周期数"],
        result_formats: ["数据表格", "柱状图"],
      },
    },
    evidence: [],
    next_step: "auto_continue",
  };
}
