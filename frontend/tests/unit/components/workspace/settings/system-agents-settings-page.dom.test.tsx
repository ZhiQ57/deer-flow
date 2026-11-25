import { afterEach, beforeEach, expect, test, rs } from "@rstest/core";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";

import { SystemAgentsSettingsPage } from "@/components/workspace/settings/system-agents-settings-page";
import type * as AdminSystemAgents from "@/core/agents/admin-system-agents";
import {
  grantSystemAgentAccess,
  loadSystemAgentGrants,
  loadSystemAgents,
  revokeSystemAgentAccess,
  type SystemAgent,
  type SystemAgentGrant,
} from "@/core/agents/admin-system-agents";
import { GatewayApiError } from "@/core/api/errors";
import type * as AdminUsers from "@/core/auth/admin-users";
import { loadAdminUsers, type AdminUser } from "@/core/auth/admin-users";
import { useAuth } from "@/core/auth/AuthProvider";
import { enUS } from "@/core/i18n/locales/en-US";
import { isStaticWebsiteOnly } from "@/core/static-mode";

rs.mock("@/core/auth/AuthProvider", () => ({ useAuth: rs.fn() }));
rs.mock("@/core/i18n/hooks", () => ({ useI18n: () => ({ t: enUS }) }));
rs.mock("@/core/auth/admin-users", () => ({
  ...(rs.requireActual<typeof AdminUsers>("@/core/auth/admin-users") as object),
  loadAdminUsers: rs.fn(),
}));
rs.mock("@/core/agents/admin-system-agents", () => ({
  ...(rs.requireActual<typeof AdminSystemAgents>(
    "@/core/agents/admin-system-agents",
  ) as object),
  loadSystemAgents: rs.fn(),
  loadSystemAgentGrants: rs.fn(),
  grantSystemAgentAccess: rs.fn(),
  revokeSystemAgentAccess: rs.fn(),
}));
rs.mock("@/core/static-mode", () => ({ isStaticWebsiteOnly: rs.fn() }));

const text = enUS.settings.systemAgents;

const admin: AdminUser = {
  id: "u-admin",
  email: "admin@example.com",
  system_role: "admin",
  needs_setup: false,
  disabled: false,
  oauth_provider: null,
};
const member: AdminUser = {
  id: "u-user",
  email: "member@example.com",
  system_role: "user",
  needs_setup: false,
  disabled: false,
  oauth_provider: null,
};
const suspended: AdminUser = {
  id: "u-suspended",
  email: "suspended@example.com",
  system_role: "user",
  needs_setup: false,
  disabled: true,
  oauth_provider: null,
};

const agent: SystemAgent = {
  name: "data-agent",
  display_name: "Data agent",
  description: "Answers data questions.",
  provider: "data_agent.agents.lead_agent.agent:build_data_agent",
  enabled: true,
  model: "default",
};

const activeGrant: SystemAgentGrant = {
  user_id: "u-user",
  email: "member@example.com",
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

const revokedGrant: SystemAgentGrant = {
  ...activeGrant,
  user_id: "u-revoked",
  email: "revoked@example.com",
  access_name: "data-agent-ef56gh78",
  enabled: false,
  revoked_at: "2026-11-25T11:00:00Z",
  active: false,
};

const auth = (role: "admin" | "user") =>
  ({ user: { id: "u-admin", system_role: role } }) as ReturnType<
    typeof useAuth
  >;

function rowFor(email: string) {
  const row = screen.getByText(email).closest("li");
  expect(row).not.toBeNull();
  return row as HTMLElement;
}

beforeEach(() => {
  rs.mocked(useAuth).mockReturnValue(auth("admin"));
  rs.mocked(isStaticWebsiteOnly).mockReturnValue(false);
  rs.mocked(loadSystemAgents).mockResolvedValue([agent]);
  rs.mocked(loadSystemAgentGrants).mockResolvedValue([]);
  rs.mocked(loadAdminUsers).mockResolvedValue([admin, member, suspended]);
});
afterEach(() => {
  cleanup();
  rs.clearAllMocks();
});

function mount() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <SystemAgentsSettingsPage />
    </QueryClientProvider>,
  );
  return client;
}

test("non-admin sees the admin-only note and loads nothing", () => {
  rs.mocked(useAuth).mockReturnValue(auth("user"));
  mount();
  expect(screen.getByText(text.adminOnly)).toBeTruthy();
  expect(loadSystemAgents).not.toHaveBeenCalled();
  expect(loadAdminUsers).not.toHaveBeenCalled();
});

test("static-website demo shows the admin-only note and loads nothing", () => {
  rs.mocked(isStaticWebsiteOnly).mockReturnValue(true);
  mount();
  expect(screen.getByText(text.adminOnly)).toBeTruthy();
  expect(loadSystemAgents).not.toHaveBeenCalled();
});

test("reload refreshes agent definitions, grants and users", async () => {
  mount();
  await screen.findByText(text.grantsEmpty);

  fireEvent.click(screen.getByRole("button", { name: text.reload }));

  await waitFor(() => expect(loadSystemAgents).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(loadSystemAgentGrants).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(loadAdminUsers).toHaveBeenCalledTimes(2));
});

test("lists configured agents and their grants with the access alias", async () => {
  rs.mocked(loadSystemAgentGrants).mockResolvedValue([activeGrant]);
  mount();

  await screen.findByText("Data agent");
  expect(screen.getByText("Answers data questions.")).toBeTruthy();
  await screen.findByText("member@example.com");
  expect(screen.getByText(text.agentName, { exact: false })).toBeTruthy();
  expect(screen.getByText("data-agent")).toBeTruthy();
  expect(screen.getByText("default")).toBeTruthy();

  const row = rowFor("member@example.com");
  expect(within(row).getByText("data-agent-ab12cd34")).toBeTruthy();
  expect(within(row).getByText(new RegExp(text.active))).toBeTruthy();
  expect(within(row).getByRole("button", { name: text.revoke })).toBeTruthy();
});

test("marks a revoked grant and offers to grant it again", async () => {
  rs.mocked(loadSystemAgentGrants).mockResolvedValue([revokedGrant]);
  mount();

  await screen.findByText("revoked@example.com");
  const row = rowFor("revoked@example.com");
  expect(within(row).getByText(new RegExp(text.revoked))).toBeTruthy();

  rs.mocked(grantSystemAgentAccess).mockResolvedValue({
    ...revokedGrant,
    enabled: true,
    revoked_at: null,
    active: true,
  });
  fireEvent.click(within(row).getByRole("button", { name: text.regrant }));

  await waitFor(() =>
    expect(grantSystemAgentAccess).toHaveBeenCalledWith(
      "data-agent",
      "u-revoked",
    ),
  );
});

test("marks an ended grant without a revoke timestamp as expired", async () => {
  rs.mocked(loadSystemAgentGrants).mockResolvedValue([
    {
      ...activeGrant,
      expires_at: "2020-01-01T00:00:00Z",
      active: false,
    },
  ]);
  mount();

  await screen.findByText("member@example.com");
  const grantRow = rowFor("member@example.com");
  expect(within(grantRow).getByText(new RegExp(text.expired))).toBeTruthy();
});

test("grants the selected user and refreshes the grant list", async () => {
  mount();
  await screen.findByText(text.grantsEmpty);

  fireEvent.keyDown(screen.getByRole("combobox", { name: text.grantUser }), {
    key: "ArrowDown",
  });
  await screen.findByRole("option", { name: "member@example.com" });
  // A disabled account is never a grant candidate: the Gateway rejects it.
  expect(
    screen.queryByRole("option", { name: "suspended@example.com" }),
  ).toBeNull();
  fireEvent.click(screen.getByRole("option", { name: "member@example.com" }));

  rs.mocked(grantSystemAgentAccess).mockResolvedValue(activeGrant);
  fireEvent.click(screen.getByRole("button", { name: text.grant }));

  await waitFor(() =>
    expect(grantSystemAgentAccess).toHaveBeenCalledWith("data-agent", "u-user"),
  );
  // The invalidation refires the grants query, so the new row appears without
  // a manual reload.
  await waitFor(() => expect(loadSystemAgentGrants).toHaveBeenCalledTimes(2));
});

test("revokes an active grant", async () => {
  rs.mocked(loadSystemAgentGrants).mockResolvedValue([activeGrant]);
  mount();
  await screen.findByText("member@example.com");

  rs.mocked(revokeSystemAgentAccess).mockResolvedValue({
    ...activeGrant,
    enabled: false,
    revoked_at: "2026-11-25T11:00:00Z",
    active: false,
  });
  fireEvent.click(
    within(rowFor("member@example.com")).getByRole("button", {
      name: text.revoke,
    }),
  );

  await waitFor(() =>
    expect(revokeSystemAgentAccess).toHaveBeenCalledWith(
      "data-agent",
      "u-user",
    ),
  );
});

test("a non-gateway grant failure falls back to the localized copy", async () => {
  mount();
  await screen.findByText(text.grantsEmpty);

  rs.mocked(grantSystemAgentAccess).mockRejectedValueOnce(
    new Error("gateway down"),
  );
  fireEvent.keyDown(screen.getByRole("combobox", { name: text.grantUser }), {
    key: "ArrowDown",
  });
  fireEvent.click(
    await screen.findByRole("option", { name: "member@example.com" }),
  );
  fireEvent.click(screen.getByRole("button", { name: text.grant }));

  expect(await screen.findByText(text.grantFailed)).toBeTruthy();
  expect(screen.queryByText("gateway down")).toBeNull();
});

test("a 409 rejection surfaces the gateway detail verbatim", async () => {
  mount();
  await screen.findByText(text.grantsEmpty);

  rs.mocked(grantSystemAgentAccess).mockRejectedValueOnce(
    new GatewayApiError({
      message: "cannot grant a disabled user",
      status: 409,
      code: null,
      params: {},
      rawMessage: "",
    }),
  );
  fireEvent.keyDown(screen.getByRole("combobox", { name: text.grantUser }), {
    key: "ArrowDown",
  });
  fireEvent.click(
    await screen.findByRole("option", { name: "member@example.com" }),
  );
  fireEvent.click(screen.getByRole("button", { name: text.grant }));

  expect(await screen.findByText("cannot grant a disabled user")).toBeTruthy();
});

test("a failed agent load shows one alert with the localized copy", async () => {
  rs.mocked(loadSystemAgents).mockRejectedValueOnce(new Error("gateway down"));
  mount();

  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(screen.getByText(text.failed)).toBeTruthy();
  expect(screen.queryByText("gateway down")).toBeNull();
});

test("a failed grant list disables the grant controls", async () => {
  rs.mocked(loadSystemAgentGrants).mockRejectedValueOnce(
    new Error("gateway down"),
  );
  mount();

  expect(await screen.findByText(text.grantsFailed)).toBeTruthy();
  expect(
    (
      screen.getByRole("combobox", {
        name: text.grantUser,
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
  expect(
    (screen.getByRole("button", { name: text.grant }) as HTMLButtonElement)
      .disabled,
  ).toBe(true);
});

test("a failed user load keeps grants visible and names the missing piece", async () => {
  rs.mocked(loadAdminUsers).mockRejectedValueOnce(new Error("gateway down"));
  rs.mocked(loadSystemAgentGrants).mockResolvedValue([activeGrant]);
  mount();

  expect(await screen.findByText(text.usersFailed)).toBeTruthy();
  expect(await screen.findByText("member@example.com")).toBeTruthy();
});
