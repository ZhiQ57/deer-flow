import type { Message } from "@langchain/langgraph-sdk";

import type { Translations } from "@/core/i18n/locales/types";
import { modelControlDisplayText } from "@/core/messages/model-control";

import type { AgentThread, AgentThreadContext } from "./types";

// Namespaced to match other internal metadata keys (``deerflow_sidecar``,
// ``deerflow_branch``) so it cannot collide with a future feature or a
// client-supplied key. Keep in sync with the backend thread_meta constant and
// the E2E mock-api constant.
export const THREAD_PINNED_METADATA_KEY = "deerflow_pinned";
export const THREAD_ARCHIVED_METADATA_KEY = "deerflow_archived";

export function isThreadArchived(thread: Pick<AgentThread, "metadata">) {
  return thread.metadata?.[THREAD_ARCHIVED_METADATA_KEY] === true;
}

// Reserved metadata key recording a thread's project membership
// (``metadata.deerflow_project_id``). Keep in sync with the backend
// thread_meta constant and the E2E mock-api constant.
export const THREAD_PROJECT_METADATA_KEY = "deerflow_project_id";

// Server-written binding between a thread and the per-user access alias of a
// system agent. Keep in sync with
// ``app.gateway.system_agents.access.SYSTEM_AGENT_THREAD_BINDING_KEY``.
export const THREAD_SYSTEM_AGENT_METADATA_KEY = "system_agent_access_name";

// Business-agent conversations live under their own fixed route segment so a
// system chat and an ordinary chat never share a URL. The per-user alias is
// still never part of the URL: the route only says "this is a business chat".
export const SYSTEM_AGENT_CHATS_PATH = "/workspace/system_agents/chats";

/**
 * The system-agent access alias bound to a thread, if any. Server-owned: a
 * thread carrying this key belongs to a business agent, so its route must stay
 * agent-agnostic even though the alias is also present in metadata.
 */
export function systemAgentOfThread(thread: {
  metadata?: Record<string, unknown> | null;
}): string | undefined {
  const accessName = thread.metadata?.[THREAD_SYSTEM_AGENT_METADATA_KEY];
  return typeof accessName === "string" && accessName ? accessName : undefined;
}

export type ChannelThreadSource = {
  type: "im_channel";
  provider: string;
  label: string;
};

type ThreadRouteContext = Pick<AgentThreadContext, "agent_name"> & {
  /**
   * The caller knows the target is a system-agent conversation. Needed when
   * only a thread id is at hand: the alias is not in the URL and the thread
   * metadata carrying the binding is not loaded.
   */
  system_agent?: boolean | null;
};

type ThreadRouteTarget =
  | string
  | {
      thread_id: string;
      context?: Pick<AgentThreadContext, "agent_name"> | null;
      metadata?: Record<string, unknown> | null;
    };

/**
 * The custom agent owning a thread, from its run context first and then its
 * stored metadata; undefined for default-agent conversations.
 *
 * A system agent is deliberately reported as undefined: its name is a per-user
 * alias resolved server-side at run time, never part of a URL.
 */
export function agentNameOfThread(thread: {
  context?: Pick<AgentThreadContext, "agent_name"> | null;
  metadata?: Record<string, unknown> | null;
}): string | undefined {
  if (systemAgentOfThread(thread)) {
    return undefined;
  }
  const contextAgent = thread.context?.agent_name;
  if (contextAgent) {
    return contextAgent;
  }
  const metaAgent = thread.metadata?.agent_name;
  return typeof metaAgent === "string" && metaAgent ? metaAgent : undefined;
}

/**
 * The in-app path of a conversation. System-agent chats use the fixed
 * `system_agents` segment; custom-agent chats live under their agent; every
 * other thread uses the generic chat route.
 */
export function pathOfThread(
  thread: ThreadRouteTarget,
  context?: ThreadRouteContext | null,
) {
  const threadId = typeof thread === "string" ? thread : thread.thread_id;
  const encodedThreadId = encodeURIComponent(threadId);
  // A bound thread carries the alias in metadata, but the alias is a per-user
  // capability and must not enter a URL; only the route family says it is a
  // business conversation.
  const systemAgentThread =
    typeof thread === "string"
      ? context?.system_agent === true
      : systemAgentOfThread(thread) !== undefined;
  if (systemAgentThread) {
    return `${SYSTEM_AGENT_CHATS_PATH}/${encodedThreadId}`;
  }
  const agentName =
    typeof thread === "string"
      ? context?.agent_name
      : agentNameOfThread(thread);

  return agentName
    ? `/workspace/agents/${encodeURIComponent(agentName)}/chats/${encodedThreadId}`
    : `/workspace/chats/${encodedThreadId}`;
}

export function textOfMessage(message: Message) {
  const selectedModelText = modelControlDisplayText(message);
  if (selectedModelText !== null) return selectedModelText;
  if (typeof message.content === "string") {
    return message.content;
  } else if (Array.isArray(message.content)) {
    // Flat join ("") for single-line consumers (input box, titles); the rendered
    // body uses extractContentFromMessage, which joins multi-part content with "\n".
    const text = message.content
      .map((part) =>
        typeof part === "string" ? part : part.type === "text" ? part.text : "",
      )
      .join("");
    return text.length > 0 ? text : null;
  }
  return null;
}

/**
 * The thread's title, or `untitledLabel` when it has none. UI callers pass
 * the localized `t.pages.untitled`; export filenames keep the English default.
 */
export function titleOfThread(thread: AgentThread, untitledLabel = "Untitled") {
  return thread.values?.title ?? untitledLabel;
}

export function isThreadPinned(thread: Pick<AgentThread, "metadata">) {
  return thread.metadata?.[THREAD_PINNED_METADATA_KEY] === true;
}

export function projectIdOfThread(
  thread: Pick<AgentThread, "metadata">,
): string | null {
  const projectId = thread.metadata?.[THREAD_PROJECT_METADATA_KEY];
  return typeof projectId === "string" && projectId.length > 0
    ? projectId
    : null;
}

export function sortPinnedThreads<T extends Pick<AgentThread, "metadata">>(
  threads: readonly T[],
) {
  return threads
    .map((thread, index) => ({ thread, index }))
    .sort((left, right) => {
      const pinnedDiff =
        Number(isThreadPinned(right.thread)) -
        Number(isThreadPinned(left.thread));
      return pinnedDiff || left.index - right.index;
    })
    .map(({ thread }) => thread);
}

/**
 * English fallback names for providers without a localized
 * `threads.origin.providers.*` entry (and for callers without translations).
 */
const CHANNEL_PROVIDER_LABELS: Record<string, string> = {
  buzz: "Buzz",
  dingtalk: "DingTalk",
  discord: "Discord",
  feishu: "Feishu",
  github: "GitHub",
  qq: "QQ",
  slack: "Slack",
  telegram: "Telegram",
  wechat: "WeChat",
  wecom: "WeCom",
};

/**
 * A provider's display name: the localized `threads.origin.providers.*` entry
 * when `t` is given and knows it, else the English name, else the raw id (an
 * unknown provider only).
 */
export function labelOfChannelProvider(
  provider: string,
  t?: Pick<Translations, "threads">,
): string {
  const localized: Record<string, string> | undefined =
    t?.threads.origin.providers;
  if (localized && Object.hasOwn(localized, provider)) {
    return localized[provider]!;
  }
  return Object.hasOwn(CHANNEL_PROVIDER_LABELS, provider)
    ? CHANNEL_PROVIDER_LABELS[provider]!
    : provider;
}

export function channelSourceOfThread(
  thread: Pick<AgentThread, "metadata">,
  t?: Pick<Translations, "threads">,
): ChannelThreadSource | null {
  const source = thread.metadata?.channel_source;
  if (!source || typeof source !== "object" || Array.isArray(source)) {
    return null;
  }

  if (Reflect.get(source, "type") !== "im_channel") {
    return null;
  }

  const provider = Reflect.get(source, "provider");
  if (typeof provider !== "string" || provider.trim().length === 0) {
    return null;
  }

  const normalizedProvider = provider.trim().toLowerCase();
  return {
    type: "im_channel",
    provider: normalizedProvider,
    label: labelOfChannelProvider(normalizedProvider, t),
  };
}
