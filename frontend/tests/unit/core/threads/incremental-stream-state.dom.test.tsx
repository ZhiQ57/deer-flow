import type { Message } from "@langchain/langgraph-sdk";
import { expect, rs, test } from "@rstest/core";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import { createElement, type ReactNode } from "react";

import { I18nContext } from "@/core/i18n/context";
import { enUS } from "@/core/i18n/locales/en-US";
import { DEFAULT_LOCAL_SETTINGS } from "@/core/settings/local";
import type { AgentThreadState, GoalState } from "@/core/threads/types";

import { queryIntentArtifact } from "../../fixtures/query-intent";

type StreamOptions = {
  onCustomEvent?: (event: unknown) => void;
  onUpdateEvent?: (
    data: unknown,
    options: {
      mutate: (
        update:
          | Partial<AgentThreadState>
          | ((previous: AgentThreadState) => Partial<AgentThreadState>),
      ) => void;
    },
  ) => void;
};

const streamMockState = rs.hoisted(() => {
  const existingMessage = {
    type: "ai",
    id: "message-1",
    content: "Already streamed",
  } as Message;
  return {
    existingMessage,
    options: undefined as StreamOptions | undefined,
    values: {
      title: "Before",
      messages: [existingMessage],
      artifacts: ["old.md"],
      todos: [{ content: "old", status: "pending" as const }],
      goal: null,
    } as AgentThreadState,
  };
});

const existingMessage = streamMockState.existingMessage;

rs.mock("@langchain/langgraph-sdk/react", () => ({
  useStream: (options: StreamOptions) => {
    streamMockState.options = options;
    return {
      isLoading: true,
      messages: streamMockState.values.messages,
      stop: async () => undefined,
      submit: async () => undefined,
      values: streamMockState.values,
    };
  },
}));

test("updates rendered thread state without receiving a values frame", async () => {
  const { useThreadStream } = await import("@/core/threads/hooks");
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const wrapper = ({ children }: { children: ReactNode }) =>
    createElement(
      QueryClientProvider,
      { client: queryClient },
      createElement(
        I18nContext.Provider,
        {
          value: {
            locale: "en-US",
            setLocale: () => undefined,
            t: enUS,
          },
        },
        children,
      ),
    );
  const { rerender, result } = renderHook(
    () =>
      useThreadStream({
        context: DEFAULT_LOCAL_SETTINGS.context,
        isMock: true,
        threadId: "thread-1",
      }),
    { wrapper },
  );

  const goal = {
    objective: "Finish the report",
    status: "active",
    created_at: "2026-09-02T00:00:00Z",
    updated_at: "2026-09-02T00:01:00Z",
    continuation_count: 1,
    max_continuations: 8,
    no_progress_count: 0,
  } as GoalState;
  const toolArtifacts = [
    {
      handle: "art_12345678",
      tool_name: "make_report",
      tool_call_id: "call-1",
      call_index: 0,
      artifact_type: "file",
      display_name: "report.csv",
      real_ref: "/mnt/user-data/outputs/report.csv",
    },
  ];
  const todos = [{ content: "Draft", status: "in_progress" as const }];

  act(() => {
    streamMockState.options?.onUpdateEvent?.(
      { agent: { messages: [existingMessage], summary_text: "internal" } },
      {
        mutate() {
          throw new Error("irrelevant updates must not mutate thread values");
        },
      },
    );
  });

  act(() => {
    streamMockState.options?.onUpdateEvent?.(
      {
        agent: {
          artifacts: ["report.md"],
          tool_artifacts: toolArtifacts,
          goal,
          // The same message also arrives through messages-tuple. The update
          // path must not apply it a second time.
          messages: [existingMessage],
          title: "After",
          todos,
        },
      },
      {
        mutate(update) {
          const patch =
            typeof update === "function"
              ? update(streamMockState.values)
              : update;
          streamMockState.values = { ...streamMockState.values, ...patch };
        },
      },
    );
    rerender();
  });

  expect(result.current.thread.values).toMatchObject({
    artifacts: ["old.md", "report.md"],
    tool_artifacts: toolArtifacts,
    goal,
    title: "After",
    todos,
  });
  expect(result.current.thread.messages).toEqual([existingMessage]);
});

test("displays identified label events once, replaces them with durable messages and isolates threads", async () => {
  const { useThreadStream } = await import("@/core/threads/hooks");
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const wrapper = ({ children }: { children: ReactNode }) =>
    createElement(
      QueryClientProvider,
      { client: queryClient },
      createElement(
        I18nContext.Provider,
        { value: { locale: "en-US", setLocale: () => undefined, t: enUS } },
        children,
      ),
    );
  const canonical: Message[] = [
    { id: "human-query", type: "human", content: "显示标签" },
    {
      id: "ai-query",
      type: "ai",
      content: "",
      tool_calls: [{ name: "publish_intent_labels", id: "labels-1", args: {} }],
    },
  ];
  streamMockState.values = { title: "Intent", messages: canonical };
  const { result, rerender, unmount } = renderHook(
    ({ threadId }) =>
      useThreadStream({
        context: DEFAULT_LOCAL_SETTINGS.context,
        isMock: true,
        threadId,
      }),
    { wrapper, initialProps: { threadId: "intent-thread" } },
  );
  const event = {
    type: "data-agent_labels",
    message_id: "query-labels:labels-1",
    tool_call_id: "labels-1",
    labels: queryIntentArtifact(),
  };
  const labelMessages = () =>
    result.current.thread.messages.filter(
      (message) => message.id === event.message_id,
    );
  act(() => {
    streamMockState.options?.onCustomEvent?.(event);
    streamMockState.options?.onCustomEvent?.(event);
  });
  expect(labelMessages()).toHaveLength(1);
  expect(streamMockState.values.messages).toBe(canonical);

  act(() =>
    streamMockState.options?.onCustomEvent?.({ type: "stream_replay_gap" }),
  );
  expect(labelMessages()).toHaveLength(0);
  act(() => streamMockState.options?.onCustomEvent?.(event));
  expect(labelMessages()).toHaveLength(1);

  const durable = {
    id: event.message_id,
    type: "tool",
    name: "publish_intent_labels",
    tool_call_id: event.tool_call_id,
    content: '{"ok":true}',
    artifact: { ...queryIntentArtifact(), summary: "Durable label payload" },
  } as Message;
  act(() => {
    streamMockState.values = {
      ...streamMockState.values,
      messages: [...canonical, durable],
    };
    rerender({ threadId: "intent-thread" });
  });
  await waitFor(() => {
    expect(labelMessages()).toHaveLength(1);
    expect(labelMessages()[0]).toBe(durable);
  });
  act(() => streamMockState.options?.onCustomEvent?.(event));
  expect(labelMessages()).toHaveLength(1);
  expect(labelMessages()[0]).toBe(durable);

  act(() => {
    streamMockState.values = { title: "Other thread", messages: [] };
    rerender({ threadId: "another-thread" });
  });
  await waitFor(() => expect(labelMessages()).toHaveLength(0));
  unmount();
  queryClient.clear();
});
