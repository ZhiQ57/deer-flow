import type { Message } from "@langchain/langgraph-sdk";

export type QueryLabelSource = "user" | "database" | "derived";

export type QueryIntentLabel = {
  label: string;
  value: string;
  source: QueryLabelSource;
  normalized?: string;
  evidence?: string;
};

export type QueryIntentEvidence = Record<string, unknown>;

/** After labels: finish the turn and wait for input, or do the next step automatically. */
export type QueryIntentNextStep = "wait_for_user" | "auto_continue";

export const QUERY_TYPES = [
  "明细查询",
  "单值统计",
  "分组统计",
  "趋势分析",
  "对比分析",
  "排名分析",
  "分布分析",
  "交叉分析",
] as const;

export const TIME_GRANULARITIES = ["日", "周", "月", "季度", "年"] as const;
export const RESULT_FORMATS = [
  "文字回答",
  "数据表格",
  "柱状图",
  "折线图",
  "饼图",
] as const;

export type QueryIntentLabels = {
  query_title: string;
  query_objects: string[];
  query_type: (typeof QUERY_TYPES)[number] | null;
  business_metrics: string[];
  analysis_dimensions: string[];
  filters: {
    conditions: string[];
    time: {
      start_date: string | null;
      end_date: string | null;
      time_basis: string | null;
      granularity: (typeof TIME_GRANULARITIES)[number] | null;
    };
    sort_by: string[];
    limit: number | null;
  };
  presentation: {
    fields: string[];
    result_formats: (typeof RESULT_FORMATS)[number][];
  };
};

export type QueryIntentArtifact = {
  intent: string;
  summary?: string | null;
  labels: QueryIntentLabels | QueryIntentLabel[];
  evidence: QueryIntentEvidence[];
  next_step: QueryIntentNextStep;
};

export type QuerySqlResultArtifact = {
  version: 1;
  kind: "data_query_sql_result";
  service_name: "data_query";
  snapshot_id: string;
  data_source_id: string;
  validation: {
    valid: true;
    executable_sql: string;
    sql_sha256: string;
    validation_digest: string;
    snapshot_id: string;
    database_type: "postgresql" | "mysql";
    binding_fingerprint: string;
  };
  execution:
    | {
        version: 1;
        ok: true;
        snapshot_id: string;
        validation_digest: string;
        columns: string[];
        rows: Record<string, unknown>[];
        row_count: number;
        returned_row_count: number;
        truncated: boolean;
        empty: boolean;
        duration_ms?: number;
      }
    | {
        version: 1;
        ok: false;
        snapshot_id: string;
        validation_digest: string;
        error_code: string;
        error_category?: string;
        error_message?: string;
        retryable?: boolean;
        recommended_action?: string;
        duration_ms?: number;
      }
    | null;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readMessageArtifact(message: Message): unknown {
  const direct = Reflect.get(message, "artifact");
  if (direct !== undefined) return direct;
  const additionalKwargs = message.additional_kwargs;
  return isRecord(additionalKwargs) ? additionalKwargs.artifact : undefined;
}

function isBoundedString(value: unknown, max: number): value is string {
  return (
    typeof value === "string" && value.trim().length > 0 && value.length <= max
  );
}

const SQL_EXECUTION_ERROR_CODES = new Set([
  "SQL_BINDING_MISMATCH",
  "SQL_DSN_MISSING",
  "SQL_EXECUTION_FAILED",
  "SQL_TIMEOUT",
  "SQL_CANCELLED",
  "SQL_EXECUTION_ALREADY_ATTEMPTED",
]);

const DATA_QUERY_INTERNAL_KINDS = new Set([
  "data_query_labels",
  "data_query_review_response",
  "data_query_sql_request",
  "data_query_sql_response",
  "data_query_sql_result",
]);

const DATA_QUERY_INTERNAL_ERROR_LABELS: Record<string, string> = {
  SQL_STAGE_NOT_APPROVED: "SQL 阶段尚未获得查询意图确认",
  SQL_SUBAGENT_FAILED: "SQL 子任务执行失败",
  SQL_SUBAGENT_CONTRACT_INVALID: "SQL 子任务返回格式不符合 DataAgent 合同",
  SQL_SUBAGENT_TOOL_RESULT_INVALID: "SQL 子任务未产生有效的校验/执行结果",
  SQL_BINDING_MISMATCH: "SQL 绑定与当前查询快照不一致",
  SQL_DSN_MISSING: "数据库连接配置缺失",
  SQL_EXECUTION_FAILED: "SQL 执行失败",
  SQL_TIMEOUT: "SQL 执行超时",
  SQL_CANCELLED: "SQL 执行已取消",
  SQL_EXECUTION_ALREADY_ATTEMPTED: "SQL 已执行过，拒绝重复执行",
};

const QUERY_INTENT_LABELS: Record<string, string> = {
  aggregation: "聚合统计",
  ranking: "排序查询",
  trend: "趋势分析",
  detail: "明细查询",
  comparison: "对比分析",
  drilldown: "下钻分析",
};

function parseJsonRecordText(text: string): Record<string, unknown> | null {
  const trimmed = text.trim();
  if (!trimmed.startsWith("{") || !trimmed.endsWith("}")) return null;
  try {
    const parsed: unknown = JSON.parse(trimmed);
    return isRecord(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

function looksLikeEntityExtractPayload(
  value: Record<string, unknown>,
): boolean {
  const queryContext = isRecord(value.query_context)
    ? value.query_context
    : value;
  return (
    typeof queryContext.original_query === "string" &&
    typeof queryContext.intent === "string" &&
    (Array.isArray(queryContext.entities) || Array.isArray(queryContext.labels))
  );
}

export function formatDataQueryInternalErrorCode(
  errorCode: string,
): string | null {
  if (!errorCode.startsWith("SQL_")) return null;
  const label = DATA_QUERY_INTERNAL_ERROR_LABELS[errorCode] ?? "SQL 子任务失败";
  return `${label}（${errorCode}）`;
}

export function summarizeDataQueryInternalPayloadText(
  text: string,
): string | null {
  const payload = parseJsonRecordText(text);
  if (!payload) return null;

  const errorCode = payload.error_code;
  if (
    payload.version === 1 &&
    payload.ok === false &&
    typeof errorCode === "string" &&
    errorCode.startsWith("SQL_")
  ) {
    return formatDataQueryInternalErrorCode(errorCode);
  }

  if (looksLikeEntityExtractPayload(payload)) {
    return "实体抽取结果已进入查询标签流程。";
  }

  if (
    typeof payload.ok === "boolean" &&
    ("error" in payload ||
      "intent" in payload ||
      "labels" in payload ||
      "query_context" in payload)
  ) {
    if (payload.ok === false) {
      const rawError = payload.error;
      if (typeof rawError === "string" && rawError.trim()) {
        const summary =
          formatDataQueryInternalErrorCode(rawError.trim()) ?? rawError.trim();
        return `内部工具执行失败，已隐藏协议内容。${summary ? `(${summary})` : ""}`;
      }
      return "内部工具执行失败，已隐藏协议内容。";
    }
    return "内部工具结果已转为结构化展示。";
  }

  const kind = payload.kind;
  if (
    payload.version !== 1 ||
    typeof kind !== "string" ||
    !DATA_QUERY_INTERNAL_KINDS.has(kind)
  ) {
    return null;
  }

  switch (kind) {
    case "data_query_labels":
      return "查询意图已转为标签卡片展示。";
    case "data_query_review_response":
      return "查询意图确认已记录。";
    case "data_query_sql_result":
      return "SQL 查询结果已转为结构化卡片展示。";
    case "data_query_sql_response":
      return "SQL 子任务返回了未完成的内部响应，已隐藏协议内容。";
    case "data_query_sql_request":
      return "SQL 子任务请求已提交，已隐藏内部协议内容。";
    default:
      return "DataAgent 内部协议内容已隐藏。";
  }
}

export function isDataQueryInternalPayloadText(text: string): boolean {
  return summarizeDataQueryInternalPayloadText(text) !== null;
}

export function formatQueryIntentLabel(intent: string): string {
  return QUERY_INTENT_LABELS[intent] ?? "查询意图";
}

function parseLabel(value: unknown): QueryIntentLabel | null {
  if (!isRecord(value)) return null;
  if (!isBoundedString(value.label, 50) || !isBoundedString(value.value, 200))
    return null;
  if (
    value.source !== "user" &&
    value.source !== "database" &&
    value.source !== "derived"
  )
    return null;
  if (
    value.normalized !== undefined &&
    value.normalized !== null &&
    !isBoundedString(value.normalized, 200)
  )
    return null;
  if (
    value.evidence !== undefined &&
    value.evidence !== null &&
    !isBoundedString(value.evidence, 500)
  )
    return null;
  return {
    label: value.label,
    value: value.value,
    source: value.source,
    ...(value.normalized ? { normalized: value.normalized } : {}),
    ...(value.evidence ? { evidence: value.evidence } : {}),
  };
}

function parseEvidence(value: unknown): QueryIntentEvidence | null {
  return isRecord(value) ? value : null;
}

function parseNextStep(value: unknown): QueryIntentNextStep | null {
  if (value === "wait_for_user" || value === "stop") return "wait_for_user";
  if (value === "auto_continue" || value === "auto") return "auto_continue";
  return null;
}

/** Read the removed `approval.required` flag as the corresponding next step. */
function legacyApprovalNextStep(value: unknown): QueryIntentNextStep | null {
  if (!isRecord(value) || typeof value.required !== "boolean") return null;
  return value.required ? "wait_for_user" : "auto_continue";
}

/** Resolve `next_step`, displaying waiting for input when absent or malformed. */
function resolveNextStep(value: Record<string, unknown>): QueryIntentNextStep {
  if (value.next_step !== undefined) {
    return parseNextStep(value.next_step) ?? "wait_for_user";
  }
  return legacyApprovalNextStep(value.approval) ?? "wait_for_user";
}

function parseStringList(value: unknown): string[] | null {
  if (value === undefined || value === null) return [];
  if (
    !Array.isArray(value) ||
    value.length > 100 ||
    value.some((item) => !isBoundedString(item, 200))
  ) {
    return null;
  }
  return (value as string[]).map((item) => item.trim());
}

function isOptionalString(
  value: unknown,
  max: number,
): value is string | null | undefined {
  return value === undefined || value === null || isBoundedString(value, max);
}

function isOptionalEnum<T extends string>(
  value: unknown,
  options: readonly T[],
): value is T | null | undefined {
  return (
    value === undefined ||
    value === null ||
    options.some((item) => item === value)
  );
}

function isOptionalDate(value: unknown): value is string | null | undefined {
  if (value === undefined || value === null) return true;
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value))
    return false;
  const date = new Date(`${value}T00:00:00Z`);
  return (
    !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value
  );
}

function parseStructuredLabels(value: unknown): QueryIntentLabels | null {
  if (!isRecord(value) || !isBoundedString(value.query_title, 100)) return null;
  if (!isOptionalEnum(value.query_type, QUERY_TYPES)) return null;

  const queryObjects = parseStringList(value.query_objects);
  const businessMetrics = parseStringList(value.business_metrics);
  const analysisDimensions = parseStringList(value.analysis_dimensions);
  const filters = value.filters ?? {};
  const presentation = value.presentation ?? {};
  if (
    !queryObjects ||
    !businessMetrics ||
    !analysisDimensions ||
    !isRecord(filters) ||
    !isRecord(presentation)
  )
    return null;

  const conditions = parseStringList(filters.conditions);
  const sortBy = parseStringList(filters.sort_by);
  const time = filters.time ?? {};
  const fields = parseStringList(presentation.fields);
  const resultFormats = parseStringList(presentation.result_formats);
  if (!conditions || !sortBy || !isRecord(time) || !fields || !resultFormats)
    return null;
  if (
    !isOptionalDate(time.start_date) ||
    !isOptionalDate(time.end_date) ||
    (time.start_date && time.end_date && time.start_date > time.end_date) ||
    !isOptionalString(time.time_basis, 200) ||
    !isOptionalEnum(time.granularity, TIME_GRANULARITIES) ||
    (filters.limit !== undefined &&
      filters.limit !== null &&
      (typeof filters.limit !== "number" ||
        !Number.isSafeInteger(filters.limit) ||
        filters.limit < 1)) ||
    resultFormats.some(
      (format) => !RESULT_FORMATS.some((allowed) => allowed === format),
    )
  )
    return null;

  return {
    query_title: value.query_title.trim(),
    query_objects: queryObjects,
    query_type: value.query_type ?? null,
    business_metrics: businessMetrics,
    analysis_dimensions: analysisDimensions,
    filters: {
      conditions,
      time: {
        start_date: time.start_date ?? null,
        end_date: time.end_date ?? null,
        time_basis:
          typeof time.time_basis === "string" ? time.time_basis.trim() : null,
        granularity: time.granularity ?? null,
      },
      sort_by: sortBy,
      limit: typeof filters.limit === "number" ? filters.limit : null,
    },
    presentation: {
      fields,
      result_formats:
        resultFormats as QueryIntentLabels["presentation"]["result_formats"],
    },
  };
}

export function parseDataQueryLabelsArtifact(
  value: unknown,
): QueryIntentArtifact | null {
  if (!isRecord(value) || !isBoundedString(value.intent, 100)) return null;
  if (!isOptionalString(value.summary, 500)) return null;
  if (!Array.isArray(value.evidence) || value.evidence.length > 30) return null;

  let labels: QueryIntentArtifact["labels"];
  if (Array.isArray(value.labels)) {
    // Old conversations keep their original labels and provenance.
    if (value.labels.length === 0 || value.labels.length > 30) return null;
    const legacyLabels = value.labels.map(parseLabel);
    if (legacyLabels.some((label) => label === null)) return null;
    labels = legacyLabels as QueryIntentLabel[];
  } else {
    const structuredLabels = parseStructuredLabels(value.labels);
    if (!structuredLabels) return null;
    labels = structuredLabels;
  }

  const evidence = value.evidence.map(parseEvidence);
  if (evidence.some((item) => item === null)) return null;
  return {
    intent: value.intent,
    summary: value.summary,
    labels,
    evidence: evidence as QueryIntentEvidence[],
    next_step: resolveNextStep(value),
  };
}

/**
 * Parse the `publish_intent_labels` ToolMessage content.
 *
 * The artifact carries the full labels; the content repeats the next step as
 * `{"ok": true, "next_step": "wait_for_user" | "auto_continue"}`. Historical
 * `stop`/`auto` values are normalized, and missing or unknown values display
 * waiting for user input.
 */
export function parseDataQueryLabelsContent(
  value: unknown,
): { ok: true; next_step: QueryIntentNextStep } | null {
  let payload: unknown = value;
  if (typeof value === "string") {
    payload = parseJsonRecordText(value);
  }
  if (!isRecord(payload) || payload.ok !== true) return null;
  return {
    ok: true,
    next_step: parseNextStep(payload.next_step) ?? "wait_for_user",
  };
}

export function parseDataQueryLabelsEvent(
  event: unknown,
): QueryIntentArtifact | null {
  if (!isRecord(event) || event.type !== "data_query_labels") return null;
  return parseDataQueryLabelsArtifact(event.labels);
}

/** Give a live event the identity of its eventual persisted ToolMessage. */
export function dataQueryLabelsEventMessage(event: unknown): Message | null {
  const artifact = parseDataQueryLabelsEvent(event);
  if (
    !artifact ||
    !isRecord(event) ||
    !isBoundedString(event.tool_call_id, 200) ||
    !isBoundedString(event.message_id, 250)
  )
    return null;
  return {
    id: event.message_id,
    type: "tool",
    name: "publish_intent_labels",
    tool_call_id: event.tool_call_id,
    content: "",
    artifact,
    status: "success",
  } as Message;
}

/** Overlay live labels without writing synthetic messages into the SDK manager. */
export function mergeDataQueryLabelsMessages(
  messages: Message[],
  liveLabels: Message[],
): Message[] {
  const existingIds = new Set(messages.map((message) => message.id));
  const pending = new Map<string, Message>();
  for (const message of liveLabels) {
    if (message.id && !existingIds.has(message.id))
      pending.set(message.id, message);
  }
  if (pending.size === 0) return messages;

  const latestCallIndex = new Map<string, number>();
  messages.forEach((message, index) => {
    if (message.type !== "ai") return;
    for (const call of message.tool_calls ?? []) {
      if (
        call.id &&
        (call.name === "publish_intent_labels" ||
          call.name === "publish_query_labels")
      ) {
        latestCallIndex.set(call.id, index);
      }
    }
  });
  const merged: Message[] = [];
  messages.forEach((message, index) => {
    merged.push(message);
    for (const [id, labelMessage] of pending) {
      if (
        labelMessage.type === "tool" &&
        latestCallIndex.get(labelMessage.tool_call_id) === index
      ) {
        merged.push(labelMessage);
        pending.delete(id);
      }
    }
  });
  return [...merged, ...pending.values()];
}

export function extractDataQueryLabelsArtifact(
  message: Message,
): QueryIntentArtifact | null {
  if (
    message.type !== "tool" ||
    (message.name !== "publish_intent_labels" &&
      message.name !== "publish_query_labels")
  )
    return null;
  return parseDataQueryLabelsArtifact(readMessageArtifact(message));
}

export function isDataQueryLabelsToolMessage(message: Message): boolean {
  return extractDataQueryLabelsArtifact(message) !== null;
}

export function findLatestDataQueryIntentMessage(messages: Message[]) {
  return (
    [...messages]
      .reverse()
      .find((message) => extractDataQueryLabelsArtifact(message) !== null) ??
    null
  );
}

function formatIntentList(values: readonly string[]): string {
  const normalized = values
    .map((value) => value.trim())
    .filter((value) => value.length > 0);
  return normalized.length > 0 ? normalized.join("、") : "未指定";
}

function formatIntentText(value: string | null | undefined): string {
  const normalized = value?.trim();
  if (normalized) return normalized;
  return "未指定";
}

function formatIntentTimeRange(
  time: QueryIntentLabels["filters"]["time"],
): string {
  if (time.start_date && time.end_date) {
    return `${time.start_date} 至 ${time.end_date}`;
  }
  if (time.start_date) return `自 ${time.start_date}`;
  if (time.end_date) return `截至 ${time.end_date}`;
  return "未指定";
}

function formatIntentLimit(limit: number | null): string {
  return limit === null ? "未指定" : `前 ${limit} 条`;
}

/**
 * Build the visible user message that asks DataAgent to republish its labels.
 *
 * Only changed fields are listed, each as `旧值 → 新值`, so the model sees a
 * focused revision request instead of a full copy of the current labels.
 */
export function buildIntentRevisionRequest(
  original: QueryIntentLabels,
  revised: QueryIntentLabels,
): string {
  const changes: string[] = [];
  const add = (label: string, before: string, after: string) => {
    if (before !== after) {
      changes.push(`- ${label}：${before} → ${after}`);
    }
  };

  add(
    "查询主题",
    formatIntentText(original.query_title),
    formatIntentText(revised.query_title),
  );
  add(
    "查询对象",
    formatIntentList(original.query_objects),
    formatIntentList(revised.query_objects),
  );
  add(
    "查询类型",
    formatIntentText(original.query_type),
    formatIntentText(revised.query_type),
  );
  add(
    "业务指标",
    formatIntentList(original.business_metrics),
    formatIntentList(revised.business_metrics),
  );
  add(
    "分析维度",
    formatIntentList(original.analysis_dimensions),
    formatIntentList(revised.analysis_dimensions),
  );
  add(
    "状态条件",
    formatIntentList(original.filters.conditions),
    formatIntentList(revised.filters.conditions),
  );
  add(
    "时间范围",
    formatIntentTimeRange(original.filters.time),
    formatIntentTimeRange(revised.filters.time),
  );
  add(
    "时间口径",
    formatIntentText(original.filters.time.time_basis),
    formatIntentText(revised.filters.time.time_basis),
  );
  add(
    "时间粒度",
    formatIntentText(original.filters.time.granularity),
    formatIntentText(revised.filters.time.granularity),
  );
  add(
    "排序",
    formatIntentList(original.filters.sort_by),
    formatIntentList(revised.filters.sort_by),
  );
  add(
    "数量限制",
    formatIntentLimit(original.filters.limit),
    formatIntentLimit(revised.filters.limit),
  );
  add(
    "字段分布",
    formatIntentList(original.presentation.fields),
    formatIntentList(revised.presentation.fields),
  );
  add(
    "结果展示",
    formatIntentList(original.presentation.result_formats),
    formatIntentList(revised.presentation.result_formats),
  );

  return [
    "[意图标签修改请求]",
    ...changes,
    "",
    "请按修改请求重新发布完整意图标签，并根据当前用户意图选择 next_step：wait_for_user 表示展示后结束本轮、等待用户输入；auto_continue 表示展示后自动执行下一步。",
  ].join("\n");
}

export function parseDataQuerySqlResultArtifact(
  value: unknown,
): QuerySqlResultArtifact | null {
  if (!isRecord(value)) return null;
  if (
    value.version !== 1 ||
    value.kind !== "data_query_sql_result" ||
    value.service_name !== "data_query" ||
    !isBoundedString(value.snapshot_id, 200) ||
    !isBoundedString(value.data_source_id, 128) ||
    !isRecord(value.validation) ||
    value.validation.valid !== true ||
    !isBoundedString(value.validation.executable_sql, 50_000) ||
    !isBoundedString(value.validation.sql_sha256, 200) ||
    !isBoundedString(value.validation.validation_digest, 200) ||
    value.validation.snapshot_id !== value.snapshot_id ||
    (value.validation.database_type !== "postgresql" &&
      value.validation.database_type !== "mysql") ||
    !isBoundedString(value.validation.binding_fingerprint, 200)
  )
    return null;

  let execution: QuerySqlResultArtifact["execution"] = null;
  if (value.execution !== undefined && value.execution !== null) {
    if (!isRecord(value.execution)) return null;
    if (
      value.execution.version !== 1 ||
      value.execution.snapshot_id !== value.snapshot_id ||
      value.execution.validation_digest !== value.validation.validation_digest
    )
      return null;
    if (
      value.execution.ok === false &&
      typeof value.execution.error_code === "string" &&
      SQL_EXECUTION_ERROR_CODES.has(value.execution.error_code)
    ) {
      if (
        value.execution.duration_ms !== undefined &&
        (typeof value.execution.duration_ms !== "number" ||
          !Number.isFinite(value.execution.duration_ms) ||
          value.execution.duration_ms < 0)
      )
        return null;
      if (
        value.execution.error_category !== undefined &&
        value.execution.error_category !== null &&
        !isBoundedString(value.execution.error_category, 100)
      )
        return null;
      if (
        value.execution.error_message !== undefined &&
        value.execution.error_message !== null &&
        !isBoundedString(value.execution.error_message, 500)
      )
        return null;
      if (
        value.execution.retryable !== undefined &&
        typeof value.execution.retryable !== "boolean"
      )
        return null;
      if (
        value.execution.recommended_action !== undefined &&
        value.execution.recommended_action !== null &&
        !isBoundedString(value.execution.recommended_action, 100)
      )
        return null;
      execution = {
        version: 1,
        ok: false,
        snapshot_id: value.execution.snapshot_id,
        validation_digest: value.execution.validation_digest,
        error_code: value.execution.error_code,
        ...(typeof value.execution.error_category === "string"
          ? { error_category: value.execution.error_category }
          : {}),
        ...(typeof value.execution.error_message === "string"
          ? { error_message: value.execution.error_message }
          : {}),
        ...(typeof value.execution.retryable === "boolean"
          ? { retryable: value.execution.retryable }
          : {}),
        ...(typeof value.execution.recommended_action === "string"
          ? { recommended_action: value.execution.recommended_action }
          : {}),
        ...(typeof value.execution.duration_ms === "number"
          ? { duration_ms: value.execution.duration_ms }
          : {}),
      };
    } else {
      if (value.execution.ok !== true) return null;
      if (
        !Array.isArray(value.execution.columns) ||
        value.execution.columns.length > 200 ||
        value.execution.columns.some((item) => !isBoundedString(item, 200))
      )
        return null;
      if (
        !Array.isArray(value.execution.rows) ||
        value.execution.rows.length > 500 ||
        value.execution.rows.some((row) => !isRecord(row))
      )
        return null;
      try {
        if (JSON.stringify(value.execution.rows).length > 100_000) return null;
      } catch {
        return null;
      }
      const rowCount = value.execution.row_count;
      const returnedRowCount = value.execution.returned_row_count;
      if (
        typeof rowCount !== "number" ||
        !Number.isInteger(rowCount) ||
        rowCount < 0
      )
        return null;
      if (
        typeof returnedRowCount !== "number" ||
        !Number.isInteger(returnedRowCount) ||
        returnedRowCount < 0
      )
        return null;
      if (
        typeof value.execution.truncated !== "boolean" ||
        typeof value.execution.empty !== "boolean"
      )
        return null;
      if (
        value.execution.duration_ms !== undefined &&
        (typeof value.execution.duration_ms !== "number" ||
          !Number.isFinite(value.execution.duration_ms) ||
          value.execution.duration_ms < 0)
      )
        return null;
      if (
        returnedRowCount !== value.execution.rows.length ||
        returnedRowCount > rowCount
      )
        return null;
      if (value.execution.empty !== (rowCount === 0)) return null;
      execution = {
        version: 1,
        ok: true,
        snapshot_id: value.execution.snapshot_id,
        validation_digest: value.execution.validation_digest,
        columns: value.execution.columns as string[],
        rows: value.execution.rows as Record<string, unknown>[],
        row_count: rowCount,
        returned_row_count: returnedRowCount,
        truncated: value.execution.truncated,
        empty: value.execution.empty,
        ...(typeof value.execution.duration_ms === "number"
          ? { duration_ms: value.execution.duration_ms }
          : {}),
      };
    }
  }
  return {
    version: 1,
    kind: "data_query_sql_result",
    service_name: "data_query",
    snapshot_id: value.snapshot_id,
    data_source_id: value.data_source_id,
    validation: {
      valid: true,
      executable_sql: value.validation.executable_sql,
      sql_sha256: value.validation.sql_sha256,
      validation_digest: value.validation.validation_digest,
      snapshot_id: value.validation.snapshot_id,
      database_type: value.validation.database_type,
      binding_fingerprint: value.validation.binding_fingerprint,
    },
    execution,
  };
}

export function extractDataQuerySqlResultArtifact(
  message: Message,
): QuerySqlResultArtifact | null {
  if (message.type !== "tool" || message.name !== "task") return null;
  return parseDataQuerySqlResultArtifact(readMessageArtifact(message));
}

export function isDataQuerySqlResultToolMessage(message: Message): boolean {
  return extractDataQuerySqlResultArtifact(message) !== null;
}
