"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Role } from "@quant-ai/api-contracts";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { StateMessage } from "@/components/ui/state-message";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useToast } from "@/components/ui/toast";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { authMeQuery } from "@/lib/queries";
import { formatIstDateTime, humanize } from "@/lib/utils";

const ADMIN_USERS_KEY = ["admin-users"] as const;

export default function AdminUsersPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  const meQuery = useQuery(authMeQuery());
  const isOwner = meQuery.data?.user.role === "owner_admin";

  const usersQuery = useQuery({
    queryKey: ADMIN_USERS_KEY,
    queryFn: quantApiClient.listAdminUsers,
    enabled: isOwner,
    retry: false,
  });

  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [role, setRole] = useState<Role>("viewer");
  const [initialPassword, setInitialPassword] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [pendingUserId, setPendingUserId] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: quantApiClient.createAdminUser,
    onSuccess: async (created) => {
      setEmail("");
      setDisplayName("");
      setInitialPassword("");
      setFormError(null);
      notify(`Provisioned ${created.display_name} (${created.email}).`, "success");
      await queryClient.invalidateQueries({ queryKey: ADMIN_USERS_KEY });
    },
    onError: (err) => {
      const message =
        err instanceof ApiClientError ? err.message : "Failed to create user.";
      setFormError(message);
      notify(message, "error");
    },
  });

  const toggleStatusMutation = useMutation({
    mutationFn: ({
      userId,
      status,
    }: {
      userId: string;
      status: "active" | "suspended";
    }) => quantApiClient.updateAdminUser(userId, { status }),
    onMutate: ({ userId }) => {
      setPendingUserId(userId);
    },
    onSuccess: async (updated) => {
      notify(
        `${updated.display_name} is now ${updated.status}.`,
        "success",
      );
      await queryClient.invalidateQueries({ queryKey: ADMIN_USERS_KEY });
    },
    onError: (err) => {
      notify(
        err instanceof ApiClientError
          ? err.message
          : "Failed to update user status.",
        "error",
      );
    },
    onSettled: () => {
      setPendingUserId(null);
    },
  });

  function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    createMutation.mutate({
      email,
      display_name: displayName,
      role,
      initial_password: initialPassword,
    });
  }

  if (meQuery.isPending) {
    return (
      <div>
        <PageHeader
          title="Users"
          description="Provision and manage 2–5 trusted accounts. Public registration is disabled."
        />
        <div className="space-y-3 border-t border-line py-5">
          <Skeleton className="h-5 w-48" />
          <Skeleton className="h-24 w-full" />
        </div>
      </div>
    );
  }

  if (meQuery.isError || !meQuery.data) {
    const isUnauthorized =
      meQuery.error instanceof ApiClientError && meQuery.error.status === 401;
    return (
      <div>
        <PageHeader
          title="Users"
          description="Provision and manage 2–5 trusted accounts. Public registration is disabled."
        />
        <StateMessage
          tone={isUnauthorized ? "signin" : "error"}
          title={isUnauthorized ? "Sign in required" : "Unable to verify access"}
          description={
            isUnauthorized
              ? "Sign in with the owner_admin account to manage trusted users."
              : meQuery.error instanceof ApiClientError
                ? meQuery.error.message
                : "Could not reach the API."
          }
          action={
            isUnauthorized ? (
              <Link
                href="/login"
                className="inline-flex h-8 items-center rounded-md bg-accent px-3 text-[13px] font-medium text-accent-contrast hover:opacity-90"
              >
                Go to sign in
              </Link>
            ) : (
              <Button size="sm" onClick={() => void meQuery.refetch()}>
                Retry
              </Button>
            )
          }
        />
      </div>
    );
  }

  if (!isOwner) {
    return (
      <div>
        <PageHeader
          title="Users"
          description="Provision and manage 2–5 trusted accounts. Public registration is disabled."
        />
        <StateMessage
          tone="unavailable"
          title="Owner access required"
          description="Only the primary owner_admin account can manage trusted user access."
        />
      </div>
    );
  }

  const users = usersQuery.data?.items ?? [];

  return (
    <div>
      <PageHeader
        title="Users"
        description="Provision and manage 2–5 trusted accounts. Public registration is permanently absent."
        meta={
          usersQuery.isFetching && !usersQuery.isPending ? (
            <span>Updating</span>
          ) : undefined
        }
      />

      <Section
        id="provision-user"
        title="Provision trusted user"
        description="Create an account with a temporary password (minimum 12 characters)."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1">
              <label
                htmlFor="user-email"
                className="block text-xs font-medium text-ink-2"
              >
                Email
              </label>
              <input
                id="user-email"
                type="email"
                required
                placeholder="trader@example.in"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={createMutation.isPending}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60"
              />
            </div>

            <div className="space-y-1">
              <label
                htmlFor="user-display-name"
                className="block text-xs font-medium text-ink-2"
              >
                Display name
              </label>
              <input
                id="user-display-name"
                type="text"
                required
                placeholder="Display Name"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                disabled={createMutation.isPending}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60"
              />
            </div>

            <div className="space-y-1">
              <label
                htmlFor="user-role"
                className="block text-xs font-medium text-ink-2"
              >
                Role
              </label>
              <select
                id="user-role"
                value={role}
                onChange={(e) => setRole(e.target.value as Role)}
                disabled={createMutation.isPending}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60"
              >
                <option value="viewer">Viewer (read-only)</option>
                <option value="trader">Trader</option>
                <option value="owner_admin">Owner admin</option>
              </select>
            </div>

            <div className="space-y-1">
              <label
                htmlFor="user-password"
                className="block text-xs font-medium text-ink-2"
              >
                Initial password
              </label>
              <input
                id="user-password"
                type="password"
                required
                minLength={12}
                placeholder="Minimum 12 characters"
                value={initialPassword}
                onChange={(e) => setInitialPassword(e.target.value)}
                disabled={createMutation.isPending}
                className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60"
              />
            </div>
          </div>

          {formError ? (
            <p role="alert" className="text-xs text-neg">
              {formError}
            </p>
          ) : null}

          <div className="flex justify-end">
            <Button
              type="submit"
              variant="primary"
              disabled={createMutation.isPending}
              className="min-h-10 sm:min-h-8"
            >
              {createMutation.isPending ? "Provisioning..." : "Provision user"}
            </Button>
          </div>
        </form>
      </Section>

      <Section
        id="provisioned-accounts"
        title="Provisioned accounts"
        description={`${users.length} account${users.length === 1 ? "" : "s"}`}
      >
        {usersQuery.isPending ? (
          <div className="space-y-2">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        ) : usersQuery.isError ? (
          <StateMessage
            tone="error"
            title="Unable to load accounts"
            description={
              usersQuery.error instanceof ApiClientError
                ? usersQuery.error.message
                : "Request failed."
            }
            action={
              <Button size="sm" onClick={() => void usersQuery.refetch()}>
                Retry
              </Button>
            }
          />
        ) : users.length === 0 ? (
          <StateMessage
            tone="empty"
            title="No provisioned accounts"
            description="Provisioned accounts will appear here."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-line text-xs font-medium text-ink-2">
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Name
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Email
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Role
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Status
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Created
                  </th>
                  <th scope="col" className="py-2 text-right font-medium">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {users.map((u) => {
                  const isSelf = u.id === meQuery.data.user.id;
                  const isUpdating = pendingUserId === u.id;
                  return (
                    <tr key={u.id} className="hover:bg-hover/50">
                      <td className="py-2.5 pr-4 font-medium text-ink">
                        {u.display_name}
                      </td>
                      <td className="py-2.5 pr-4 font-mono text-xs text-ink-2">
                        {u.email}
                      </td>
                      <td className="py-2.5 pr-4 text-xs text-ink-2">
                        {humanize(u.role)}
                      </td>
                      <td className="py-2.5 pr-4">
                        <StatusIndicator
                          tone={u.status === "active" ? "pos" : "neg"}
                          label={humanize(u.status)}
                        />
                      </td>
                      <td className="py-2.5 pr-4 text-xs tabular-nums text-ink-2">
                        {formatIstDateTime(u.created_at)}
                      </td>
                      <td className="py-2.5 text-right">
                        {isSelf ? (
                          <span className="text-xs text-ink-muted">Current</span>
                        ) : (
                          <Button
                            size="sm"
                            variant={u.status === "active" ? "danger" : "secondary"}
                            disabled={isUpdating}
                            onClick={() =>
                              toggleStatusMutation.mutate({
                                userId: u.id,
                                status:
                                  u.status === "active" ? "suspended" : "active",
                              })
                            }
                          >
                            {isUpdating
                              ? "Updating..."
                              : u.status === "active"
                                ? "Suspend"
                                : "Activate"}
                          </Button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}
