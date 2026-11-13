import { afterEach, describe, expect, it, rs } from "@rstest/core";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import type { ReactNode } from "react";

import { QueryIntentCard } from "@/components/workspace/messages/query-intent-card";
import { I18nContext } from "@/core/i18n/context";
import { enUS } from "@/core/i18n/locales/en-US";
import { zhCN } from "@/core/i18n/locales/zh-CN";
import {
  parseDataQueryLabelsArtifact,
  type QueryIntentArtifact,
} from "@/core/messages/data-query";

import { queryIntentArtifact } from "../../../fixtures/query-intent";

afterEach(cleanup);

function view(
  artifact: QueryIntentArtifact,
  {
    locale = "zh-CN",
    disabled,
    onSubmitRevision,
  }: {
    locale?: "zh-CN" | "en-US";
    disabled?: boolean;
    onSubmitRevision?: (text: string) => boolean | Promise<boolean>;
  } = {},
): ReactNode {
  return (
    <I18nContext.Provider
      value={{
        locale,
        setLocale: () => undefined,
        t: locale === "zh-CN" ? zhCN : enUS,
      }}
    >
      <QueryIntentCard
        artifact={artifact}
        disabled={disabled}
        onSubmitRevision={onSubmitRevision}
      />
    </I18nContext.Provider>
  );
}

function panel(title: string) {
  const heading = screen.getByRole("heading", { level: 3, name: title });
  const section = heading.closest("section");
  expect(section).not.toBeNull();
  return within(section!);
}

function detail(title: string) {
  const term = screen.getByText(title, { selector: "dt" });
  return within(term.parentElement!);
}

function legacyArtifact(): QueryIntentArtifact {
  const parsed = parseDataQueryLabelsArtifact({
    intent: "ranking",
    summary: "查询华东销售额最高的商品",
    labels: [
      { label: "地区", value: "华东", source: "user" },
      {
        label: "指标",
        value: "销售额",
        source: "database",
        evidence: "销售额口径",
      },
    ],
    evidence: [],
    approval: {
      flow_id: "ABCDEFGH",
      required: true,
      reason: "存在未消歧义，需要人工审批",
      next_tool: "ask_intent_approval",
    },
  });
  expect(parsed).not.toBeNull();
  return parsed!;
}

describe("QueryIntentCard", () => {
  it("renders the seven categories and keeps each value in its matching section", () => {
    render(view(queryIntentArtifact()));

    expect(
      screen.getByRole("heading", { level: 2, name: zhCN.queryIntent.title }),
    ).not.toBeNull();
    expect(
      screen
        .getAllByRole("heading", { level: 3 })
        .map((heading) => heading.textContent),
    ).toEqual([
      "查询主题",
      "查询对象",
      "查询类型",
      "业务指标",
      "分析维度",
      "筛选条件",
      "预期呈现",
    ]);
    expect(panel("查询主题").getByText("COS统计")).not.toBeNull();
    expect(panel("查询对象").getByText("治疗周期")).not.toBeNull();
    expect(panel("查询类型").getByText("分组统计")).not.toBeNull();
    expect(panel("业务指标").getByText("移植周期数")).not.toBeNull();
    expect(panel("分析维度").getByText("手术类型")).not.toBeNull();
    expect(detail("状态条件").getByText("状态=已完成")).not.toBeNull();
    expect(
      detail("时间范围").getByText("2026-01-01 至 2026-01-31"),
    ).not.toBeNull();
    expect(detail("时间口径").getByText("治疗周期创建日期")).not.toBeNull();
    expect(detail("时间粒度").getByText("月")).not.toBeNull();
    expect(detail("排序与数量限制").getByText("移植周期数降序")).not.toBeNull();
    expect(detail("排序与数量限制").getByText("前 10 条")).not.toBeNull();
    expect(detail("字段分布").getByText("可移植冷冻")).not.toBeNull();
    expect(detail("结果展示").getByText("数据表格")).not.toBeNull();
    expect(detail("结果展示").getByText("柱状图")).not.toBeNull();
    expect(screen.getByText(zhCN.queryIntent.adjustHint)).not.toBeNull();
    expect(screen.getByText(zhCN.queryIntent.autoContinue)).not.toBeNull();
    expect(screen.queryByText("自动通过")).toBeNull();
  });

  it.each(["zh-CN", "en-US"] as const)(
    "shows canonical next_step badges in %s",
    (locale) => {
      const copy = locale === "zh-CN" ? zhCN.queryIntent : enUS.queryIntent;
      const { rerender } = render(view(queryIntentArtifact(), { locale }));
      expect(screen.getByText(copy.autoContinue)).not.toBeNull();
      expect(screen.queryByText(copy.waitingForUser)).toBeNull();

      const waiting = queryIntentArtifact();
      waiting.next_step = "wait_for_user";
      rerender(view(waiting, { locale }));
      expect(screen.getByText(copy.waitingForUser)).not.toBeNull();
      expect(screen.queryByText(copy.autoContinue)).toBeNull();
      expect(screen.queryByText("待确认")).toBeNull();
      expect(screen.queryByText("Waiting for confirmation")).toBeNull();
    },
  );

  it.each([
    ["stop", "等待用户输入"],
    ["auto", "自动继续"],
  ])("renders historical next_step %s as %s", (nextStep, label) => {
    const parsed = parseDataQueryLabelsArtifact({
      ...queryIntentArtifact(),
      next_step: nextStep,
    });
    expect(parsed).not.toBeNull();
    render(view(parsed!));
    expect(screen.getByText(label)).not.toBeNull();
    expect(screen.queryByText("待确认")).toBeNull();
  });

  it("shows unspecified data without implying unrestricted filters or invented formats", () => {
    const artifact = parseDataQueryLabelsArtifact({
      ...queryIntentArtifact(),
      summary: null,
      labels: { query_title: "患者明细" },
    });
    expect(artifact).not.toBeNull();
    render(view(artifact!));

    expect(panel("查询对象").getByText("未指定")).not.toBeNull();
    expect(detail("时间口径").getByText("未指定")).not.toBeNull();
    expect(detail("时间范围").getByText("未指定")).not.toBeNull();
    expect(detail("排序与数量限制").getByText("未指定")).not.toBeNull();
    expect(detail("结果展示").getByText("未指定")).not.toBeNull();
    expect(screen.queryByText("数据表格")).toBeNull();
    expect(screen.queryByText("无限制")).toBeNull();
    expect(screen.getByText(zhCN.queryIntent.description)).not.toBeNull();
  });

  it("keeps one-sided date ranges explicit and updates when labels change", () => {
    const artifact = queryIntentArtifact();
    artifact.labels.filters.time.end_date = null;
    const { rerender } = render(view(artifact));
    expect(detail("时间范围").getByText("自 2026-01-01")).not.toBeNull();

    const updated = queryIntentArtifact();
    updated.labels.filters.time.start_date = null;
    updated.labels.filters.time.end_date = "2026-02-28";
    rerender(view(updated));
    expect(detail("时间范围").getByText("截至 2026-02-28")).not.toBeNull();
    expect(screen.queryByText("自 2026-01-01")).toBeNull();
  });

  it("localizes static labels, enums, next_step and evidence counts in English", () => {
    const artifact = queryIntentArtifact();
    artifact.next_step = "wait_for_user";
    artifact.evidence = [{ source: "clinical_metrics" }];
    render(view(artifact, { locale: "en-US" }));

    expect(panel("Query type").getByText("Grouped aggregation")).not.toBeNull();
    expect(detail("Time granularity").getByText("Month")).not.toBeNull();
    expect(detail("Result formats").getByText("Data table")).not.toBeNull();
    expect(detail("Sorting and limit").getByText("Top 10")).not.toBeNull();
    expect(screen.getByText("Waiting for user input")).not.toBeNull();
    expect(screen.getByText("1 query evidence item linked")).not.toBeNull();
    expect(screen.queryByText(zhCN.queryIntent.queryTitle)).toBeNull();
  });

  it("keeps historical labels readable without the old approval card", () => {
    render(view(legacyArtifact()));

    expect(screen.getByText("排序查询")).not.toBeNull();
    expect(screen.getByText("地区: 华东", { exact: false })).not.toBeNull();
    expect(screen.getByText("(数据库口径)")).not.toBeNull();
    expect(screen.getByText(zhCN.queryIntent.waitingForUser)).not.toBeNull();
    expect(screen.queryByText("存在未消歧义，需要人工审批")).toBeNull();
  });

  it("edits a section locally, cancels cleanly and submits changed fields", async () => {
    const onSubmitRevision = rs.fn(async (_text: string) => true);
    render(view(queryIntentArtifact(), { onSubmitRevision }));

    fireEvent.click(screen.getByRole("button", { name: "编辑 查询主题" }));
    const input = screen.getByRole("textbox", { name: "查询主题" });
    fireEvent.change(input, { target: { value: "临时主题" } });
    fireEvent.click(screen.getByRole("button", { name: "取消" }));

    expect(panel("查询主题").getByText("COS统计")).not.toBeNull();
    expect(screen.queryByRole("button", { name: "提交修改" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "编辑 查询主题" }));
    fireEvent.change(screen.getByRole("textbox", { name: "查询主题" }), {
      target: { value: "IVF 统计" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存" }));

    expect(panel("查询主题").getByText("IVF 统计")).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "提交修改" }));

    await waitFor(() => expect(onSubmitRevision).toHaveBeenCalledTimes(1));
    const text = onSubmitRevision.mock.calls[0]![0];
    expect(text.startsWith("[意图标签修改请求]")).toBe(true);
    expect(text).toContain("- 查询主题：COS统计 → IVF 统计");
    expect(text).not.toContain("- 查询对象：");
    expect(text).toContain("根据当前用户意图选择 next_step");
    expect(text).toContain("wait_for_user");
    expect(text).toContain("auto_continue");
    expect(text).not.toMatch(/除非|否则|确认|审批|\bstop\b/);
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "提交修改" })).toBeNull(),
    );
  });

  it("edits list values and result formats before submitting", async () => {
    const onSubmitRevision = rs.fn(async (_text: string) => true);
    render(view(queryIntentArtifact(), { onSubmitRevision }));

    fireEvent.click(screen.getByRole("button", { name: "编辑 查询对象" }));
    fireEvent.change(screen.getByRole("textbox", { name: "查询对象" }), {
      target: { value: "患者" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存" }));
    expect(panel("查询对象").getByText("患者")).not.toBeNull();
    expect(panel("查询对象").queryByText("治疗周期")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "编辑 预期呈现" }));
    fireEvent.click(screen.getByRole("button", { name: "折线图" }));
    fireEvent.click(screen.getByRole("button", { name: "保存" }));
    expect(detail("结果展示").getByText("折线图")).not.toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "提交修改" }));
    await waitFor(() => expect(onSubmitRevision).toHaveBeenCalledTimes(1));
    const text = onSubmitRevision.mock.calls[0]![0];
    expect(text).toContain("- 查询对象：患者、治疗周期 → 患者");
    expect(text).toContain(
      "- 结果展示：数据表格、柱状图 → 数据表格、柱状图、折线图",
    );
  });

  it("edits filter fields including date, limit and granularity controls", () => {
    render(
      view(queryIntentArtifact(), { onSubmitRevision: rs.fn(() => true) }),
    );

    fireEvent.click(screen.getByRole("button", { name: "编辑 筛选条件" }));
    fireEvent.change(screen.getByLabelText("开始日期"), {
      target: { value: "2026-02-01" },
    });
    fireEvent.change(screen.getByLabelText("结束日期"), {
      target: { value: "" },
    });
    fireEvent.change(screen.getByLabelText("数量限制"), {
      target: { value: "" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存" }));

    expect(detail("时间范围").getByText("自 2026-02-01")).not.toBeNull();
    expect(detail("排序与数量限制").queryByText("前 10 条")).toBeNull();
  });

  it("disables editing while the thread runs and hides it without a callback", () => {
    const onSubmitRevision = rs.fn(() => true);
    const { rerender } = render(
      view(queryIntentArtifact(), { disabled: true, onSubmitRevision }),
    );
    expect(
      screen
        .getByRole("button", {
          name: "编辑 查询主题",
        })
        .hasAttribute("disabled"),
    ).toBe(true);

    rerender(view(queryIntentArtifact()));
    expect(screen.queryByRole("button", { name: "编辑 查询主题" })).toBeNull();
  });

  it("shows pending state, keeps the draft when submission fails and allows retry", async () => {
    let resolveSubmit: (sent: boolean) => void = () => undefined;
    const onSubmitRevision = rs.fn(
      () =>
        new Promise<boolean>((resolve) => {
          resolveSubmit = resolve;
        }),
    );
    render(view(queryIntentArtifact(), { onSubmitRevision }));

    fireEvent.click(screen.getByRole("button", { name: "编辑 查询主题" }));
    fireEvent.change(screen.getByRole("textbox", { name: "查询主题" }), {
      target: { value: "待提交主题" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存" }));
    fireEvent.click(screen.getByRole("button", { name: "提交修改" }));

    const submitting = screen.getByRole("button", { name: "提交中" });
    expect(submitting.hasAttribute("disabled")).toBe(true);

    await act(async () => {
      resolveSubmit(false);
    });

    await waitFor(() =>
      expect(screen.getByText("提交修改失败，请重试。")).not.toBeNull(),
    );
    expect(panel("查询主题").getByText("待提交主题")).not.toBeNull();
    expect(screen.getByRole("button", { name: "提交修改" })).not.toBeNull();
  });

  it("renders untrusted values as text without creating markup", () => {
    const artifact = queryIntentArtifact();
    artifact.labels.query_title = '<img src=x onerror="alert(1)">';
    artifact.labels.query_objects = ["患者".repeat(80)];
    const { container } = render(view(artifact));

    expect(
      panel("查询主题").getByText(artifact.labels.query_title),
    ).not.toBeNull();
    expect(container.querySelector("img")).toBeNull();
    expect(
      panel("查询对象").getByText(artifact.labels.query_objects[0]!),
    ).not.toBeNull();
  });
});
