import {
  afterEach,
  beforeEach,
  describe,
  expect,
  test,
  rs,
} from "@rstest/core";

import {
  grantSystemAgentAccess,
  loadSystemAgentGrants,
  loadSystemAgents,
  revokeSystemAgentAccess,
} from "@/core/agents/admin-system-agents";
import { GatewayApiError } from "@/core/api/errors";

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

const agent = {
  name: "data-agent",
  display_name: "Data agent",
  description: "Answers data questions.",
  provider: "data_agent.agents.lead_agent.agent:build_data_agent",
  enabled: true,
  model: "default",
};

const grant = {
  user_id: "u-1",
  email: "user@example.com",
  agent_name: "data-agent",
  access_name: "data-agent-ab12cd34",
  enabled: true,
  granted_by: "u-admin",
  created_at: "2026-11-25T10:00:00Z",
  updated_at: "2026-11-25T10:00:00Z",
  expires_at: null,
  revoked_at: null,
  active: true,
};

describe("admin system-agent client", () => {
  let originalFetch: typeof globalThis.fetch;

  beforeEach(() => {
    originalFetch = globalThis.fetch;
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  test("loadSystemAgents requests the admin list endpoint", async () => {
    const fetchSpy = rs.fn(async () => jsonResponse([agent]));
    globalThis.fetch = fetchSpy as unknown as typeof globalThis.fetch;

    const agents = await loadSystemAgents();

    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/v1/admin/system-agents",
      expect.objectContaining({ method: "GET" }),
    );
    expect(agents).toEqual([agent]);
  });

  test("loadSystemAgentGrants encodes the configured agent name", async () => {
    const fetchSpy = rs.fn(async () => jsonResponse([grant]));
    globalThis.fetch = fetchSpy as unknown as typeof globalThis.fetch;

    const grants = await loadSystemAgentGrants("data agent/v1");

    const [url, init] = rs.mocked(fetchSpy).mock.calls[0] as unknown as [
      string,
      RequestInit,
    ];
    expect(url).toBe("/api/v1/admin/system-agents/data%20agent%2Fv1/grants");
    expect(init.method).toBe("GET");
    expect(grants).toEqual([grant]);
  });

  test("grantSystemAgentAccess POSTs the user id and parses the grant", async () => {
    const fetchSpy = rs.fn(async () => jsonResponse(grant, 201));
    globalThis.fetch = fetchSpy as unknown as typeof globalThis.fetch;

    const created = await grantSystemAgentAccess("data-agent", "u-1");

    const [url, init] = rs.mocked(fetchSpy).mock.calls[0] as unknown as [
      string,
      RequestInit & { body: string },
    ];
    expect(url).toBe("/api/v1/admin/system-agents/data-agent/grants");
    expect(init.method).toBe("POST");
    expect(init.headers).toMatchObject({ "Content-Type": "application/json" });
    expect(JSON.parse(init.body)).toEqual({ user_id: "u-1" });
    expect(created).toEqual(grant);
  });

  test("revokeSystemAgentAccess DELETEs the encoded user id", async () => {
    const revoked = {
      ...grant,
      enabled: false,
      revoked_at: "2026-11-25T11:00:00Z",
      active: false,
    };
    const fetchSpy = rs.fn(async () => jsonResponse(revoked));
    globalThis.fetch = fetchSpy as unknown as typeof globalThis.fetch;

    const result = await revokeSystemAgentAccess("data-agent", "u 1/id");

    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/v1/admin/system-agents/data-agent/grants/u%201%2Fid",
      expect.objectContaining({ method: "DELETE" }),
    );
    expect(result).toEqual(revoked);
  });

  test("a 403 surfaces the gateway detail as the error message", async () => {
    globalThis.fetch = rs.fn(async () =>
      jsonResponse(
        { detail: "system agent grants require an admin credential" },
        403,
      ),
    ) as unknown as typeof globalThis.fetch;

    const error = await grantSystemAgentAccess("data-agent", "u-1").catch(
      (err: unknown) => err,
    );

    expect(error).toBeInstanceOf(GatewayApiError);
    expect(error).toMatchObject({
      status: 403,
      message: "system agent grants require an admin credential",
    });
  });

  test("a malformed grant rejects instead of rendering a phantom row", async () => {
    globalThis.fetch = rs.fn(async () =>
      jsonResponse([{ email: "missing-id@example.com" }]),
    ) as unknown as typeof globalThis.fetch;

    await expect(loadSystemAgentGrants("data-agent")).rejects.toThrow();
  });
});
