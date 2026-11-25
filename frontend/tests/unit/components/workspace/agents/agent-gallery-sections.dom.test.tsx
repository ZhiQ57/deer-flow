import { afterEach, describe, expect, it, rs } from "@rstest/core";
import { cleanup, render, screen, within } from "@testing-library/react";

import { AgentGallery } from "@/components/workspace/agents/agent-gallery";
import type { Agent } from "@/core/agents";
import { enUS } from "@/core/i18n/locales/en-US";

const { agents } = rs.hoisted(() => ({
  agents: { current: [] as Agent[] },
}));

rs.mock("next/navigation", () => ({
  useRouter: () => ({ push: rs.fn() }),
}));
rs.mock("@/core/agents", () => ({
  useAgents: () => ({ agents: agents.current, isLoading: false }),
  useImportAgentPackage: () => ({ mutateAsync: rs.fn(), isPending: false }),
}));
rs.mock("@/core/i18n/hooks", () => ({ useI18n: () => ({ t: enUS }) }));
rs.mock("sonner", () => ({ toast: { success: rs.fn(), error: rs.fn() } }));
// The card has its own routing test; keep this test on the gallery grouping.
rs.mock("@/components/workspace/agents/agent-card", () => ({
  AgentCard: ({ agent }: { agent: Agent }) => (
    <div data-testid="agent-card">{agent.display_name ?? agent.name}</div>
  ),
}));

const systemAgent: Agent = {
  name: "data-agent-abcd1234",
  display_name: "Data Agent",
  description: "",
  model: null,
  tool_groups: null,
  skills: null,
  system_agent: true,
  system_agent_name: "data-agent",
};

const customAgent: Agent = {
  name: "reviewer",
  display_name: "Reviewer",
  description: "",
  model: null,
  tool_groups: null,
  skills: null,
};

afterEach(cleanup);

function section(name: string): HTMLElement {
  const heading = screen.getByRole("heading", { level: 2, name });
  const element = heading.closest("section");
  expect(element).not.toBeNull();
  return element as HTMLElement;
}

describe("agent gallery groups", () => {
  it("separates granted system agents from the user's own agents", () => {
    agents.current = [systemAgent, customAgent];
    render(<AgentGallery />);

    const systemSection = section(enUS.agents.systemAgents);
    const customSection = section(enUS.agents.customAgents);

    expect(within(systemSection).getByText("Data Agent")).toBeTruthy();
    expect(within(systemSection).queryByText("Reviewer")).toBeNull();
    expect(within(customSection).getByText("Reviewer")).toBeTruthy();
    expect(within(customSection).queryByText("Data Agent")).toBeNull();
    // The separator is decorative, so it has role="none" and no accessible name.
    expect(document.querySelector('[data-slot="separator"]')).not.toBeNull();
  });

  it("keeps the custom-agent grid without a system section when no grant exists", () => {
    agents.current = [customAgent];
    render(<AgentGallery />);

    expect(
      screen.queryByRole("heading", {
        level: 2,
        name: enUS.agents.systemAgents,
      }),
    ).toBeNull();
    expect(document.querySelector('[data-slot="separator"]')).toBeNull();
    expect(within(section(enUS.agents.customAgents)).getByText("Reviewer")).toBeTruthy();
  });

  it("shows an empty custom-agent hint when only system agents are granted", () => {
    agents.current = [systemAgent];
    render(<AgentGallery />);

    const customSection = section(enUS.agents.customAgents);
    expect(within(customSection).getByText(enUS.agents.customAgentsEmpty)).toBeTruthy();
  });
});
