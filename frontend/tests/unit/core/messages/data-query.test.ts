import { type Message } from "@langchain/langgraph-sdk";
import { describe, expect, it } from "@rstest/core";

import {
  buildIntentRevisionRequest,
  dataQueryLabelsEventMessage,
  extractDataQueryLabelsArtifact,
  mergeDataQueryLabelsMessages,
  parseDataQueryLabelsArtifact,
  parseDataQueryLabelsContent,
  parseDataQueryLabelsEvent,
  parseDataQuerySqlResultArtifact,
  summarizeDataQueryInternalPayloadText,
} from "@/core/messages/data-query";
import { getMessageGroups } from "@/core/messages/utils";

import { queryIntentArtifact } from "../../fixtures/query-intent";

function legacyLabels() {
  return [
    {
      label: "指标",
      value: "销售额",
      source: "database" as const,
      evidence: "销售额口径",
    },
  ];
}

function artifact() {
  return {
    intent: "ranking",
    summary: "查询华东销售额最高的商品",
    labels: legacyLabels(),
    evidence: [],
    next_step: "wait_for_user" as const,
  };
}

/** Shapes persisted by the removed ask_intent_approval flow. */
function legacyArtifact(required: boolean) {
  return {
    intent: "ranking",
    summary: "查询华东销售额最高的商品",
    labels: legacyLabels(),
    evidence: [],
    approval: {
      flow_id: "ABCDEFGH",
      required,
      reason: "需要人工审批",
      next_tool: "ask_intent_approval",
    },
  };
}

describe("parseDataQueryLabelsArtifact", () => {
  it("preserves historical flat labels and provenance", () => {
    const parsed = parseDataQueryLabelsArtifact(artifact());
    expect(parsed).toEqual(artifact());
    expect(Array.isArray(parsed?.labels) ? parsed.labels[0]?.value : null).toBe(
      "销售额",
    );
  });

  it("parses all seven categories from publish_intent_labels", () => {
    expect(parseDataQueryLabelsArtifact(queryIntentArtifact())).toEqual(
      queryIntentArtifact(),
    );
  });

  it("parses a data_query_labels custom event using the same payload contract", () => {
    expect(
      parseDataQueryLabelsEvent({
        type: "data_query_labels",
        labels: queryIntentArtifact(),
      }),
    ).toEqual(queryIntentArtifact());
    expect(
      parseDataQueryLabelsEvent({
        type: "task_running",
        labels: queryIntentArtifact(),
      }),
    ).toBeNull();
    expect(
      parseDataQueryLabelsEvent({
        type: "data_query_labels",
        labels: { ...queryIntentArtifact(), labels: [] },
      }),
    ).toBeNull();
  });

  it("keeps unspecified categories empty without inventing query conditions", () => {
    const parsed = parseDataQueryLabelsArtifact({
      ...queryIntentArtifact(),
      labels: { query_title: "患者明细" },
    });
    expect(parsed?.labels).toEqual({
      query_title: "患者明细",
      query_objects: [],
      query_type: null,
      business_metrics: [],
      analysis_dimensions: [],
      filters: {
        conditions: [],
        time: {
          start_date: null,
          end_date: null,
          time_basis: null,
          granularity: null,
        },
        sort_by: [],
        limit: null,
      },
      presentation: { fields: [], result_formats: [] },
    });
  });

  it("extracts current and historical tool artifacts from both SDK storage shapes", () => {
    for (const [name, payload] of [
      ["publish_intent_labels", queryIntentArtifact()],
      ["publish_query_labels", artifact()],
    ] as const) {
      const message = {
        type: "tool",
        name,
        content: "{}",
        tool_call_id: "labels-1",
      } as Message;
      expect(
        extractDataQueryLabelsArtifact({
          ...message,
          artifact: payload,
        } as Message),
      ).toEqual(payload);
      expect(
        extractDataQueryLabelsArtifact({
          ...message,
          additional_kwargs: { artifact: payload },
        } as Message),
      ).toEqual(payload);
      expect(
        extractDataQueryLabelsArtifact({
          ...message,
          name: "unrelated_tool",
          artifact: payload,
        } as Message),
      ).toBeNull();
    }
  });

  it("places the new tool artifact into a dedicated intent card group", () => {
    const messages = [
      { id: "human-1", type: "human", content: "显示意图标签" },
      {
        id: "ai-1",
        type: "ai",
        content: "",
        tool_calls: [
          { id: "labels-1", name: "publish_intent_labels", args: {} },
        ],
      },
      {
        id: "query-labels:labels-1",
        type: "tool",
        name: "publish_intent_labels",
        tool_call_id: "labels-1",
        content: '{"ok":true,"next_step":"auto_continue"}',
        artifact: queryIntentArtifact(),
      },
    ] as Message[];
    expect(getMessageGroups(messages).map((group) => group.type)).toEqual([
      "human",
      "assistant:processing",
      "assistant:query-intent",
    ]);
  });

  it("never opens a dedicated approval group for historical ask_intent_approval messages", () => {
    const messages = [
      { id: "human-1", type: "human", content: "显示意图标签" },
      {
        id: "ai-1",
        type: "ai",
        content: "",
        tool_calls: [
          { id: "approval-1", name: "ask_intent_approval", args: {} },
        ],
      },
      {
        id: "approval-result",
        type: "tool",
        name: "ask_intent_approval",
        tool_call_id: "approval-1",
        content: "{}",
        artifact: {
          version: 1,
          kind: "data_query_intent_approval",
          service_name: "data_query",
          flow_id: "ABCDEFGH",
          human_input: { kind: "human_input_request" },
          approval: {
            version: 1,
            flow_id: "ABCDEFGH",
            status: "awaiting_confirmation",
            action: null,
            source: null,
            request_id: "request-1",
            tool_call_id: "approval-1",
          },
        },
      },
    ] as Message[];

    expect(getMessageGroups(messages).map((group) => group.type)).toEqual([
      "human",
      "assistant:processing",
    ]);
  });

  it.each([
    { query_title: " " },
    { query_objects: "患者" },
    { query_type: "不存在的查询类型" },
    { business_metrics: [{ label: "患者数" }] },
    { analysis_dimensions: Array.from({ length: 101 }, () => "月份") },
    { filters: [] },
    { filters: { conditions: ["x".repeat(201)] } },
    { filters: { time: [] } },
    { filters: { time: { start_date: "2026-02-30" } } },
    { filters: { time: { end_date: "2026-1-1" } } },
    { filters: { time: { start_date: "2026-02-01", end_date: "2026-01-31" } } },
    { filters: { time: { time_basis: { forged: true } } } },
    { filters: { time: { granularity: "小时" } } },
    { filters: { limit: 0 } },
    { filters: { limit: -1 } },
    { filters: { limit: 1.5 } },
    { filters: { limit: true } },
    { filters: { sort_by: [false] } },
    { presentation: [] },
    { presentation: { fields: [123] } },
    { presentation: { result_formats: ["script"] } },
  ])("rejects malformed structured categories %#", (patch) => {
    const payload = queryIntentArtifact();
    expect(
      parseDataQueryLabelsArtifact({
        ...payload,
        labels: { ...payload.labels, ...patch },
      }),
    ).toBeNull();
  });

  it.each([
    ["wait_for_user", "wait_for_user"],
    ["auto_continue", "auto_continue"],
    ["stop", "wait_for_user"],
    ["auto", "auto_continue"],
  ])("normalizes next_step %s to %s", (nextStep, expected) => {
    expect(
      parseDataQueryLabelsArtifact({
        ...queryIntentArtifact(),
        next_step: nextStep,
      })?.next_step,
    ).toBe(expected);
  });

  it.each(["continue", null, undefined])(
    "displays waiting for user input for invalid or absent next_step %s",
    (nextStep) => {
      expect(
        parseDataQueryLabelsArtifact({
          ...queryIntentArtifact(),
          next_step: nextStep,
        })?.next_step,
      ).toBe("wait_for_user");
    },
  );

  it("maps legacy approval artifacts to canonical next_step values", () => {
    expect(parseDataQueryLabelsArtifact(legacyArtifact(true))?.next_step).toBe(
      "wait_for_user",
    );
    expect(parseDataQueryLabelsArtifact(legacyArtifact(false))?.next_step).toBe(
      "auto_continue",
    );
    expect(
      parseDataQueryLabelsArtifact({
        intent: "ranking",
        summary: "查询华东销售额最高的商品",
        labels: legacyLabels(),
        evidence: [],
      })?.next_step,
    ).toBe("wait_for_user");
  });

  it.each([
    ["auto_continue", true, "auto_continue"],
    ["wait_for_user", false, "wait_for_user"],
    ["auto", true, "auto_continue"],
    ["stop", false, "wait_for_user"],
  ] as const)(
    "uses explicit next_step %s over legacy approval.required=%s",
    (nextStep, required, expected) => {
      expect(
        parseDataQueryLabelsArtifact({
          ...legacyArtifact(required),
          next_step: nextStep,
        })?.next_step,
      ).toBe(expected);
    },
  );

  it.each([
    ["wait_for_user", "wait_for_user"],
    ["auto_continue", "auto_continue"],
    ["stop", "wait_for_user"],
    ["auto", "auto_continue"],
  ])("normalizes tool content next_step %s to %s", (nextStep, expected) => {
    const payload = {
      ok: true,
      next_step: nextStep,
      message: "意图标签已展示。",
    };
    expect(parseDataQueryLabelsContent(payload)).toEqual({
      ok: true,
      next_step: expected,
    });
    expect(parseDataQueryLabelsContent(JSON.stringify(payload))).toEqual({
      ok: true,
      next_step: expected,
    });
  });

  it("keeps successful tool content readable with unknown or missing next_step", () => {
    for (const nextStep of ["later", null, undefined]) {
      expect(
        parseDataQueryLabelsContent({ ok: true, next_step: nextStep }),
      ).toEqual({ ok: true, next_step: "wait_for_user" });
    }
  });

  it("rejects failed or malformed tool content", () => {
    expect(
      parseDataQueryLabelsContent({ ok: false, next_step: "auto_continue" }),
    ).toBeNull();
    expect(parseDataQueryLabelsContent("not json")).toBeNull();
  });

  it("rejects missing labels", () => {
    expect(
      parseDataQueryLabelsArtifact({ ...artifact(), labels: [] }),
    ).toBeNull();
  });

  it("rejects oversized and structurally malicious fields", () => {
    expect(
      parseDataQueryLabelsArtifact({ ...artifact(), summary: "x".repeat(501) }),
    ).toBeNull();
    expect(
      parseDataQueryLabelsArtifact({
        ...artifact(),
        labels: [
          {
            label: "指标",
            value: "x",
            source: "database",
            evidence: { forged: true },
          },
        ],
      }),
    ).toBeNull();
  });

  it("summarizes internal DataAgent payloads instead of exposing raw JSON text", () => {
    expect(
      summarizeDataQueryInternalPayloadText(
        JSON.stringify({
          original_query: "查询本月病例数",
          intent: "aggregation",
          entities: [],
          labels: [],
        }),
      ),
    ).toBe("实体抽取结果已进入查询标签流程。");
    expect(
      summarizeDataQueryInternalPayloadText(
        '{"version":1,"ok":false,"error_code":"SQL_SUBAGENT_CONTRACT_INVALID"}',
      ),
    ).toContain("SQL 子任务返回格式不符合 DataAgent 合同");
    expect(
      summarizeDataQueryInternalPayloadText(
        '{"version":1,"ok":false,"error_code":"SQL_SUBAGENT_FAILED"}',
      ),
    ).toContain("SQL 子任务执行失败");
    expect(
      summarizeDataQueryInternalPayloadText(
        '{"ok":false,"error":"当前查询阶段不允许重复发布标签。"}',
      ),
    ).toBe(
      "内部工具执行失败，已隐藏协议内容。(当前查询阶段不允许重复发布标签。)",
    );
    expect(
      summarizeDataQueryInternalPayloadText(
        '{"version":1,"kind":"data_query_sql_response","validation":{"status":"pending"}}',
      ),
    ).toBe("SQL 子任务返回了未完成的内部响应，已隐藏协议内容。");
  });
});

describe("live DataAgent label messages", () => {
  const event = () => ({
    type: "data_query_labels",
    tool_call_id: "labels-1",
    message_id: "query-labels:labels-1",
    labels: queryIntentArtifact(),
  });

  it("requires backend message and tool identities before projecting a card", () => {
    expect(
      dataQueryLabelsEventMessage({
        type: "data_query_labels",
        labels: queryIntentArtifact(),
      }),
    ).toBeNull();
    expect(
      dataQueryLabelsEventMessage({ ...event(), message_id: [] }),
    ).toBeNull();
    expect(dataQueryLabelsEventMessage(event())).toMatchObject({
      id: "query-labels:labels-1",
      type: "tool",
      name: "publish_intent_labels",
      tool_call_id: "labels-1",
      artifact: queryIntentArtifact(),
    });
  });

  it("places the live card after its tool call and lets the persisted copy win by message ID", () => {
    const live = dataQueryLabelsEventMessage(event())!;
    const messages: Message[] = [
      { id: "human-1", type: "human", content: "显示意图标签" },
      {
        id: "ai-1",
        type: "ai",
        content: "",
        tool_calls: [
          { id: "labels-1", name: "publish_intent_labels", args: {} },
        ],
      },
      { id: "ai-2", type: "ai", content: "正在查询" },
    ];
    const merged = mergeDataQueryLabelsMessages(messages, [live, live]);
    expect(merged.map((message) => message.id)).toEqual([
      "human-1",
      "ai-1",
      "query-labels:labels-1",
      "ai-2",
    ]);
    expect(
      getMessageGroups(merged).filter(
        (group) => group.type === "assistant:query-intent",
      ),
    ).toHaveLength(1);
    expect(messages).toHaveLength(3);

    const durable = {
      ...live,
      content: '{"ok":true}',
      additional_kwargs: { deerflow_message_seq: 5 },
    } as Message;
    const persisted = [messages[0]!, messages[1]!, durable, messages[2]!];
    expect(mergeDataQueryLabelsMessages(persisted, [live])).toBe(persisted);
    expect(mergeDataQueryLabelsMessages(persisted, [live])[2]).toBe(durable);
  });

  it("anchors a live publication to the latest matching tool call", () => {
    const live = dataQueryLabelsEventMessage(event())!;
    const messages: Message[] = [
      {
        id: "ai-old",
        type: "ai",
        content: "",
        tool_calls: [
          { id: "labels-1", name: "publish_intent_labels", args: {} },
        ],
      },
      { id: "human-new", type: "human", content: "更新需求" },
      {
        id: "ai-new",
        type: "ai",
        content: "",
        tool_calls: [
          { id: "labels-1", name: "publish_intent_labels", args: {} },
        ],
      },
    ];
    expect(
      mergeDataQueryLabelsMessages(messages, [live]).map(
        (message) => message.id,
      ),
    ).toEqual(["ai-old", "human-new", "ai-new", live.id]);
  });

  it("keeps separate publications that happen to reuse a provider tool-call ID", () => {
    const first = dataQueryLabelsEventMessage(event())!;
    const second = dataQueryLabelsEventMessage({
      ...event(),
      message_id: "second-publication",
    })!;
    const merged = mergeDataQueryLabelsMessages([first], [second]);
    expect(merged.map((message) => message.id)).toEqual([
      "query-labels:labels-1",
      "second-publication",
    ]);
  });
});

describe("buildIntentRevisionRequest", () => {
  function clonedLabels() {
    return JSON.parse(
      JSON.stringify(queryIntentArtifact().labels),
    ) as ReturnType<typeof queryIntentArtifact>["labels"];
  }

  it("lists only changed fields with old and new values", () => {
    const original = queryIntentArtifact().labels;
    const revised = clonedLabels();
    revised.query_title = "IVF 统计";
    revised.query_objects = ["患者"];
    revised.filters.limit = 20;

    const text = buildIntentRevisionRequest(original, revised);

    expect(text.startsWith("[意图标签修改请求]")).toBe(true);
    expect(text).toContain("- 查询主题：COS统计 → IVF 统计");
    expect(text).toContain("- 查询对象：患者、治疗周期 → 患者");
    expect(text).toContain("- 数量限制：前 10 条 → 前 20 条");
    expect(text).not.toContain("- 业务指标：");
    expect(text).not.toContain("- 分析维度：");
    expect(text).toContain("根据当前用户意图选择 next_step");
    expect(text).toContain("wait_for_user 表示展示后结束本轮、等待用户输入");
    expect(text).toContain("auto_continue 表示展示后自动执行下一步");
    expect(text).not.toMatch(/除非|否则|确认|审批|\bstop\b/);
  });

  it("renders empty values as unspecified", () => {
    const original = queryIntentArtifact().labels;
    const revised = clonedLabels();
    revised.business_metrics = [];
    revised.filters.time.time_basis = null;

    const text = buildIntentRevisionRequest(original, revised);

    expect(text).toContain(
      "- 业务指标：可移植冷冻、可移植新鲜、移植周期数 → 未指定",
    );
    expect(text).toContain("- 时间口径：治疗周期创建日期 → 未指定");
    expect(text).not.toContain("- 查询主题：");
  });
});

describe("parseDataQuerySqlResultArtifact", () => {
  it("parses a bounded SQL execution artifact", () => {
    const result = parseDataQuerySqlResultArtifact({
      version: 1,
      kind: "data_query_sql_result",
      service_name: "data_query",
      snapshot_id: "sha256:snapshot",
      data_source_id: "sales-pg",
      validation: {
        valid: true,
        executable_sql:
          "SELECT region, SUM(order_amount) FROM orders GROUP BY region LIMIT 500",
        sql_sha256: "sha256:sql",
        validation_digest: "sha256:validation",
        snapshot_id: "sha256:snapshot",
        database_type: "postgresql",
        binding_fingerprint: "sha256:binding",
      },
      execution: {
        version: 1,
        ok: true,
        snapshot_id: "sha256:snapshot",
        validation_digest: "sha256:validation",
        columns: ["region", "sum"],
        rows: [{ region: "华东", sum: 100 }],
        row_count: 1,
        returned_row_count: 1,
        truncated: false,
        empty: false,
      },
    });

    expect(
      result?.execution?.ok === true
        ? result.execution.rows[0]?.region
        : undefined,
    ).toBe("华东");
  });

  it("rejects SQL validation and execution identities that do not match the active artifact", () => {
    const base = {
      version: 1,
      kind: "data_query_sql_result",
      service_name: "data_query",
      snapshot_id: "sha256:snapshot",
      data_source_id: "sales-pg",
      validation: {
        valid: true,
        executable_sql: "SELECT region FROM orders LIMIT 500",
        sql_sha256: "sha256:sql",
        validation_digest: "sha256:validation",
        snapshot_id: "sha256:snapshot",
        database_type: "postgresql",
        binding_fingerprint: "sha256:binding",
      },
      execution: {
        version: 1,
        ok: true,
        snapshot_id: "sha256:snapshot",
        validation_digest: "sha256:validation",
        columns: ["region"],
        rows: [{ region: "华东" }],
        row_count: 1,
        returned_row_count: 1,
        truncated: false,
        empty: false,
      },
    };

    expect(
      parseDataQuerySqlResultArtifact({
        ...base,
        validation: { ...base.validation, snapshot_id: "sha256:stale" },
      }),
    ).toBeNull();
    expect(
      parseDataQuerySqlResultArtifact({
        ...base,
        execution: { ...base.execution, validation_digest: "sha256:stale" },
      }),
    ).toBeNull();
  });

  it("keeps safe execution error codes and the sanitized database primary error", () => {
    const result = parseDataQuerySqlResultArtifact({
      version: 1,
      kind: "data_query_sql_result",
      service_name: "data_query",
      snapshot_id: "sha256:snapshot",
      data_source_id: "sales-pg",
      validation: {
        valid: true,
        executable_sql: "SELECT region FROM orders LIMIT 500",
        sql_sha256: "sha256:sql",
        validation_digest: "sha256:validation",
        snapshot_id: "sha256:snapshot",
        database_type: "postgresql",
        binding_fingerprint: "sha256:binding",
      },
      execution: {
        version: 1,
        ok: false,
        snapshot_id: "sha256:snapshot",
        validation_digest: "sha256:validation",
        error_code: "SQL_EXECUTION_FAILED",
        error_category: "unknown_column",
        error_message: "Unknown column 'missing_region' in 'where clause'",
        retryable: true,
        recommended_action: "repair_sql",
      },
    });

    expect(result?.execution).toEqual({
      version: 1,
      ok: false,
      snapshot_id: "sha256:snapshot",
      validation_digest: "sha256:validation",
      error_code: "SQL_EXECUTION_FAILED",
      error_category: "unknown_column",
      error_message: "Unknown column 'missing_region' in 'where clause'",
      retryable: true,
      recommended_action: "repair_sql",
    });
    expect(
      parseDataQuerySqlResultArtifact({
        version: 1,
        kind: "data_query_sql_result",
        service_name: "data_query",
        snapshot_id: "sha256:snapshot",
        data_source_id: "sales-pg",
        validation: {
          valid: true,
          executable_sql: "SELECT region FROM orders LIMIT 500",
          sql_sha256: "sha256:sql",
          validation_digest: "sha256:validation",
          snapshot_id: "sha256:snapshot",
          database_type: "postgresql",
          binding_fingerprint: "sha256:binding",
        },
        execution: {
          version: 1,
          ok: false,
          snapshot_id: "sha256:snapshot",
          validation_digest: "sha256:validation",
          error_code: "SQL_BINDING_MISMATCH",
        },
      })?.execution,
    ).toEqual({
      version: 1,
      ok: false,
      snapshot_id: "sha256:snapshot",
      validation_digest: "sha256:validation",
      error_code: "SQL_BINDING_MISMATCH",
    });
    expect(
      parseDataQuerySqlResultArtifact({
        version: 1,
        kind: "data_query_sql_result",
        service_name: "data_query",
        snapshot_id: "sha256:snapshot",
        data_source_id: "sales-pg",
        validation: {
          valid: true,
          executable_sql: "SELECT region FROM orders LIMIT 500",
          sql_sha256: "sha256:sql",
          validation_digest: "sha256:validation",
          snapshot_id: "sha256:snapshot",
          database_type: "postgresql",
          binding_fingerprint: "sha256:binding",
        },
        execution: {
          version: 1,
          ok: false,
          snapshot_id: "sha256:snapshot",
          validation_digest: "sha256:validation",
          error_code: "postgres://secret",
        },
      }),
    ).toBeNull();
  });
});
