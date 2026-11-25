"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  grantSystemAgentAccess,
  loadSystemAgentGrants,
  loadSystemAgents,
  revokeSystemAgentAccess,
  type SystemAgent,
  type SystemAgentGrant,
} from "@/core/agents/admin-system-agents";
import { GatewayApiError } from "@/core/api/errors";
import { loadAdminUsers, type AdminUser } from "@/core/auth/admin-users";
import { useAuth } from "@/core/auth/AuthProvider";
import { useI18n } from "@/core/i18n/hooks";
import { isStaticWebsiteOnly } from "@/core/static-mode";

import { SettingsSection } from "./settings-section";

/**
 * Admin-only management of system-agent grants.
 *
 * A system agent is configured by the operator; the sole way a user can run
 * one is an administrator-issued grant, which carries a per-user access alias.
 * The page therefore lists configured agents with their grants and offers
 * grant / re-grant / revoke, never the bare configured name as a target.
 *
 * Like user management, the entry point is hidden from non-admins in the
 * settings nav and the page guards independently, because a stale dialog
 * store or `?settings=agents` deep link can still select the section.
 */
export function SystemAgentsSettingsPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const text = t.settings.systemAgents;
  const client = useQueryClient();
  // The static-website demo user is nominally an admin with no Gateway behind
  // it, so the demo shows the admin-only note instead of a doomed query.
  const canManage = user?.system_role === "admin" && !isStaticWebsiteOnly();

  const agents = useQuery({
    queryKey: ["admin-system-agents", user?.id],
    queryFn: ({ signal }) => loadSystemAgents(signal),
    enabled: canManage,
  });
  const users = useQuery({
    queryKey: ["admin-users", user?.id],
    queryFn: ({ signal }) => loadAdminUsers(signal),
    enabled: canManage,
  });

  return (
    <SettingsSection title={text.title} description={text.description}>
      {!canManage ? (
        <p>{text.adminOnly}</p>
      ) : (
        <div className="space-y-4">
          <div className="flex gap-2">
            <Button
              variant="outline"
              disabled={agents.isFetching}
              onClick={() => {
                // Reload means the whole page: agent definitions, every
                // per-agent grant list, and the candidate users.
                void client.invalidateQueries({
                  queryKey: ["admin-system-agents"],
                });
                void client.invalidateQueries({
                  queryKey: ["admin-system-agent-grants"],
                });
                void client.invalidateQueries({ queryKey: ["admin-users"] });
              }}
            >
              {text.reload}
            </Button>
          </div>
          {agents.isLoading && <p role="status">{text.loading}</p>}
          {agents.error && (
            <div role="alert" className="text-sm text-red-500">
              <p>{text.failed}</p>
            </div>
          )}
          {agents.data?.length === 0 && <p>{text.empty}</p>}
          {users.error && (
            <div role="alert" className="text-sm text-red-500">
              <p>{text.usersFailed}</p>
            </div>
          )}
          <div className="space-y-4">
            {agents.data?.map((agent) => (
              <SystemAgentCard
                key={agent.name}
                agent={agent}
                users={users.data ?? []}
                usersLoaded={users.isSuccess && !users.error}
              />
            ))}
          </div>
        </div>
      )}
    </SettingsSection>
  );
}

function SystemAgentCard({
  agent,
  users,
  usersLoaded,
}: {
  agent: SystemAgent;
  users: AdminUser[];
  usersLoaded: boolean;
}) {
  const { t } = useI18n();
  const text = t.settings.systemAgents;
  const client = useQueryClient();
  const [selectedUserId, setSelectedUserId] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const grants = useQuery({
    queryKey: ["admin-system-agent-grants", agent.name],
    queryFn: ({ signal }) => loadSystemAgentGrants(agent.name, signal),
  });

  // A revoked row keeps its alias and gets its own "grant again" action, so it
  // must not also appear in the select — one user, one control per agent.
  const knownUserIds = new Set(
    (grants.data ?? []).map((grant) => grant.user_id),
  );
  const candidates = users.filter(
    (candidate) => !candidate.disabled && !knownUserIds.has(candidate.id),
  );

  async function run(action: () => Promise<unknown>, fallback: string) {
    setPending(true);
    setError(null);
    try {
      await action();
      await client.invalidateQueries({
        queryKey: ["admin-system-agent-grants", agent.name],
      });
      // The granted user sees the agent in their own gallery; this also
      // refreshes the administrator's gallery after a self-grant.
      await client.invalidateQueries({ queryKey: ["agents"] });
    } catch (err) {
      // The Gateway's own detail text (unknown/disabled user, disabled agent)
      // is the most actionable message available; anything else falls back to
      // the localized copy instead of a raw exception blob.
      setError(
        err instanceof GatewayApiError && err.message ? err.message : fallback,
      );
    } finally {
      setPending(false);
    }
  }

  function grantAccess(userId: string) {
    void run(async () => {
      await grantSystemAgentAccess(agent.name, userId);
      setSelectedUserId("");
    }, text.grantFailed);
  }

  function revokeAccess(userId: string) {
    void run(
      () => revokeSystemAgentAccess(agent.name, userId),
      text.revokeFailed,
    );
  }

  return (
    <section className="rounded-lg border p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-medium">{agent.display_name}</h3>
            <Badge variant={agent.enabled ? "secondary" : "outline"}>
              {agent.enabled ? text.enabled : text.disabled}
            </Badge>
          </div>
          {agent.description && (
            <p className="text-muted-foreground mt-1 text-sm">
              {agent.description}
            </p>
          )}
          <p className="text-muted-foreground mt-1 text-sm">
            {text.agentName}: <span className="font-mono">{agent.name}</span>
            {agent.model && (
              <>
                {" · "}
                {text.model}: <span className="font-mono">{agent.model}</span>
              </>
            )}
          </p>
        </div>
      </div>

      {!agent.enabled && (
        <p className="text-muted-foreground mt-3 text-sm">
          {text.disabledHint}
        </p>
      )}

      <div className="mt-4 space-y-2">
        <h4 className="text-sm font-medium">{text.grantsTitle}</h4>
        {grants.isLoading && (
          <p role="status" className="text-muted-foreground text-sm">
            {text.grantsLoading}
          </p>
        )}
        {grants.error && (
          <p role="alert" className="text-sm text-red-500">
            {text.grantsFailed}
          </p>
        )}
        {grants.data?.length === 0 && (
          <p className="text-muted-foreground text-sm">{text.grantsEmpty}</p>
        )}
        {(grants.data?.length ?? 0) > 0 && (
          <ul className="space-y-2">
            {grants.data?.map((grant) => (
              <GrantRow
                key={grant.user_id}
                grant={grant}
                agentEnabled={agent.enabled}
                pending={pending}
                onGrant={() => grantAccess(grant.user_id)}
                onRevoke={() => revokeAccess(grant.user_id)}
              />
            ))}
          </ul>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-end gap-2">
        <div className="min-w-48 flex-1 space-y-1.5">
          <label
            htmlFor={`grant-user-${agent.name}`}
            className="text-sm font-medium"
          >
            {text.grantUser}
          </label>
          <Select
            value={selectedUserId}
            onValueChange={setSelectedUserId}
            disabled={
              !agent.enabled ||
              pending ||
              grants.isLoading ||
              Boolean(grants.error) ||
              candidates.length === 0
            }
          >
            <SelectTrigger
              id={`grant-user-${agent.name}`}
              className="w-full"
              aria-label={text.grantUser}
            >
              <SelectValue placeholder={text.selectUser} />
            </SelectTrigger>
            <SelectContent>
              {candidates.map((candidate) => (
                <SelectItem key={candidate.id} value={candidate.id}>
                  {candidate.email}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <Button
          disabled={!agent.enabled || pending || !selectedUserId}
          onClick={() => grantAccess(selectedUserId)}
        >
          {text.grant}
        </Button>
      </div>
      {agent.enabled &&
        usersLoaded &&
        !grants.isLoading &&
        !grants.error &&
        candidates.length === 0 && (
          <p className="text-muted-foreground mt-2 text-sm">
            {text.noEligibleUsers}
          </p>
        )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-red-500">
          {error}
        </p>
      )}
    </section>
  );
}

function GrantRow({
  grant,
  agentEnabled,
  pending,
  onGrant,
  onRevoke,
}: {
  grant: SystemAgentGrant;
  agentEnabled: boolean;
  pending: boolean;
  onGrant: () => void;
  onRevoke: () => void;
}) {
  const { t } = useI18n();
  const text = t.settings.systemAgents;
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 rounded-md border px-3 py-2">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">
          {grant.email ?? grant.user_id}
        </p>
        <p className="text-muted-foreground text-xs">
          <span className="font-mono">{grant.access_name}</span>
          {" · "}
          {grantStatusLabel(grant, text)}
          {grant.expires_at && (
            <>
              {" · "}
              {text.expiresAt} {formatTimestamp(grant.expires_at)}
            </>
          )}
        </p>
      </div>
      <Button
        variant="outline"
        disabled={pending || (!grant.active && !agentEnabled)}
        onClick={grant.active ? onRevoke : onGrant}
      >
        {grant.active ? text.revoke : text.regrant}
      </Button>
    </li>
  );
}

function grantStatusLabel(
  grant: SystemAgentGrant,
  text: {
    active: string;
    revoked: string;
    expired: string;
  },
): string {
  if (grant.active) return text.active;
  // A row that is still enabled with no revoke timestamp can only be inactive
  // because its expiry passed.
  if (grant.enabled && grant.revoked_at === null) return text.expired;
  return text.revoked;
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}
