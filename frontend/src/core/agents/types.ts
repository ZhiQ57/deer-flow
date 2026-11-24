import type { KnowledgeScopeSnapshot } from "@/core/knowledge";

export interface AgentModelSettings {
  temperature?: number | null;
  max_tokens?: number | null;
}

export type ReasoningEffort = "low" | "medium" | "high";

export interface Agent {
  name: string;
  display_name?: string | null;
  description: string;
  model: string | null;
  tool_groups: string[] | null;
  skills: string[] | null;
  mcp_plugins?: string[] | null;
  knowledge_scope?: KnowledgeScopeSnapshot | null;
  allowed_subagents?: string[] | null;
  model_settings?: AgentModelSettings | null;
  thinking_enabled?: boolean | null;
  reasoning_effort?: ReasoningEffort | null;
  /**
   * Deprecated: the Gateway keeps the field for wire compatibility and always
   * returns null. DataAgent now runs as a system agent and reaches SQL through
   * the MCP server, never through the old SQL-execution route.
   */
  service_ability?: Record<string, unknown> | null;
  /**
   * True for an administrator-granted system agent. `name` is then a per-user
   * access alias and the entry is read-only: update, delete and export are
   * rejected by the backend.
   */
  system_agent?: boolean;
  /**
   * The configured agent name (for example `data-agent`) behind `name`. New
   * conversations address it in the URL; the backend resolves the caller's
   * per-user alias only when a run is actually submitted.
   */
  system_agent_name?: string | null;
  soul?: string | null;
}

export interface CreateAgentRequest {
  name: string;
  display_name?: string | null;
  description?: string;
  model?: string | null;
  tool_groups?: string[] | null;
  skills?: string[] | null;
  mcp_plugins?: string[] | null;
  knowledge_scope?: KnowledgeScopeSnapshot | null;
  allowed_subagents?: string[] | null;
  model_settings?: AgentModelSettings | null;
  thinking_enabled?: boolean | null;
  reasoning_effort?: ReasoningEffort | null;
  soul?: string;
}

export interface PortableAgentDefinition extends CreateAgentRequest {
  name: string;
  memory_enabled?: boolean;
}

export interface AgentPackage {
  format: "deerflow.custom-agent";
  version: 1;
  agent: PortableAgentDefinition;
}

export interface UpdateAgentRequest {
  display_name?: string | null;
  description?: string | null;
  model?: string | null;
  tool_groups?: string[] | null;
  skills?: string[] | null;
  mcp_plugins?: string[] | null;
  knowledge_scope?: KnowledgeScopeSnapshot | null;
  allowed_subagents?: string[] | null;
  model_settings?: AgentModelSettings | null;
  thinking_enabled?: boolean | null;
  reasoning_effort?: ReasoningEffort | null;
  soul?: string | null;
}
