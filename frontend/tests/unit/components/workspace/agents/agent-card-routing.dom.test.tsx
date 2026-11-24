import { afterEach, describe, expect, it, rs } from "@rstest/core";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";

import { AgentCard } from "@/components/workspace/agents/agent-card";
import type { Agent } from "@/core/agents";
import { enUS } from "@/core/i18n/locales/en-US";

const { push } = rs.hoisted(() => ({ push: rs.fn() }));
rs.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
rs.mock("@/core/agents", () => ({
  useDeleteAgent: () => ({ mutateAsync: rs.fn(), isPending: false }),
  exportAgentPackage: rs.fn(),
}));
rs.mock("@/core/i18n/hooks", () => ({ useI18n: () => ({ t: enUS }) }));
rs.mock("sonner", () => ({ toast: { success: rs.fn(), error: rs.fn() } }));

const baseAgent: Agent = {
  name: "reviewer",
  display_name: "Reviewer",
  description: "",
  model: null,
  tool_groups: null,
  skills: null,
};

afterEach(() => {
  cleanup();
  push.mockClear();
});

describe("agent card chat entry", () => {
  it("opens a system agent on the configured-name chat route", () => {
    render(
      <AgentCard
        agent={{
          ...baseAgent,
          // The API names a system agent by the caller's alias and reports the
          // configured name separately.
          name: "data-agent-9f8e7d6c",
          system_agent: true,
          system_agent_name: "data-agent",
        }}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Chat" }));
    expect(push).toHaveBeenCalledWith("/workspace/chats/new?agent=data-agent");
  });

  it("keeps a custom agent on its agent-scoped chat route", () => {
    render(<AgentCard agent={baseAgent} />);

    fireEvent.click(screen.getByRole("button", { name: "Chat" }));
    expect(push).toHaveBeenCalledWith("/workspace/agents/reviewer/chats/new");
  });
});
