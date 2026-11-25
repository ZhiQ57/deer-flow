import { z } from "zod";

import { throwGatewayApiError } from "@/core/api/errors";
import { fetch } from "@/core/api/fetcher";
import { getBackendBaseURL } from "@/core/config";

/**
 * Administrator surface for system-agent access grants.
 *
 * The Gateway owns the authorization decision: a grant is the only way a user
 * receives a runnable alias, and re-granting re-enables that same alias. This
 * module only transports the administrator's intent, mirroring the admin user
 * management module (`core/auth/admin-users.ts`).
 *
 * Both payloads are parsed instead of cast, so a malformed response rejects
 * into the caller's error path rather than rendering a phantom agent or grant.
 */

export const systemAgentSchema = z.object({
  name: z.string().min(1),
  display_name: z.string(),
  description: z.string(),
  provider: z.string(),
  enabled: z.boolean(),
  model: z.string().nullable().optional().default(null),
});

export const systemAgentGrantSchema = z.object({
  user_id: z.string().min(1),
  email: z.string().nullable().optional().default(null),
  agent_name: z.string().min(1),
  access_name: z.string().min(1),
  enabled: z.boolean(),
  granted_by: z.string().nullable().optional().default(null),
  created_at: z.string(),
  updated_at: z.string(),
  expires_at: z.string().nullable().optional().default(null),
  revoked_at: z.string().nullable().optional().default(null),
  active: z.boolean(),
});

export type SystemAgent = z.infer<typeof systemAgentSchema>;
export type SystemAgentGrant = z.infer<typeof systemAgentGrantSchema>;

const systemAgentArraySchema = z.array(systemAgentSchema);
const systemAgentGrantArraySchema = z.array(systemAgentGrantSchema);

async function request(
  path: string,
  method: "GET" | "POST" | "DELETE",
  body?: unknown,
  signal?: AbortSignal,
): Promise<unknown> {
  const response = await fetch(
    `${getBackendBaseURL()}/api/v1/admin/system-agents${path}`,
    {
      method,
      signal,
      ...(body === undefined
        ? {}
        : {
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }),
    },
  );
  if (!response.ok)
    await throwGatewayApiError(response, "System agent request failed");
  return response.json();
}

export const loadSystemAgents = (
  signal?: AbortSignal,
): Promise<SystemAgent[]> =>
  request("", "GET", undefined, signal).then((data) =>
    systemAgentArraySchema.parse(data),
  );

export const loadSystemAgentGrants = (
  agentName: string,
  signal?: AbortSignal,
): Promise<SystemAgentGrant[]> =>
  request(
    `/${encodeURIComponent(agentName)}/grants`,
    "GET",
    undefined,
    signal,
  ).then((data) => systemAgentGrantArraySchema.parse(data));

export const grantSystemAgentAccess = (
  agentName: string,
  userId: string,
): Promise<SystemAgentGrant> =>
  request(`/${encodeURIComponent(agentName)}/grants`, "POST", {
    user_id: userId,
  }).then((data) => systemAgentGrantSchema.parse(data));

export const revokeSystemAgentAccess = (
  agentName: string,
  userId: string,
): Promise<SystemAgentGrant> =>
  request(
    `/${encodeURIComponent(agentName)}/grants/${encodeURIComponent(userId)}`,
    "DELETE",
  ).then((data) => systemAgentGrantSchema.parse(data));
