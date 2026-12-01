"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Role } from "@quant-ai/api-contracts";
import { useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ApiClientError, quantApiClient } from "@/lib/api-client";

export default function AdminUsersPage() {
  const queryClient = useQueryClient();
  const meQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: quantApiClient.getMe,
    retry: false,
  });

  const isOwner = meQuery.data?.user.role === "owner_admin";

  const usersQuery = useQuery({
    queryKey: ["admin-users"],
    queryFn: quantApiClient.listAdminUsers,
    enabled: isOwner,
  });

  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [role, setRole] = useState<Role>("viewer");
  const [initialPassword, setInitialPassword] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: quantApiClient.createAdminUser,
    onSuccess: async () => {
      setEmail("");
      setDisplayName("");
      setInitialPassword("");
      setFeedback("Trusted user provisioned.");
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err) => {
      setFeedback(
        err instanceof ApiClientError ? err.message : "Failed to create user.",
      );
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
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
  });

  function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFeedback(null);
    createMutation.mutate({
      email,
      display_name: displayName,
      role,
      initial_password: initialPassword,
    });
  }

  if (!isOwner) {
    return (
      <div className="mx-auto max-w-2xl">
        <Card>
          <CardHeader>
            <CardTitle>Owner Access Required</CardTitle>
            <CardDescription>
              Only the primary owner_admin account can manage trusted user access.
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
          Trusted User Management
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Provision and manage 2–5 trusted users. Public registration is permanently absent.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Provision Trusted User</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-2">
            <input
              type="email"
              required
              placeholder="trader@example.in"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 text-sm text-slate-100"
            />
            <input
              type="text"
              required
              placeholder="Display Name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 text-sm text-slate-100"
            />
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as Role)}
              className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 text-sm text-slate-100"
            >
              <option value="viewer">viewer (read-only)</option>
              <option value="trader">trader</option>
              <option value="owner_admin">owner_admin</option>
            </select>
            <input
              type="password"
              required
              minLength={12}
              placeholder="Initial Password (>=12 chars)"
              value={initialPassword}
              onChange={(e) => setInitialPassword(e.target.value)}
              className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-3 py-2 text-sm text-slate-100"
            />
            <div className="sm:col-span-2 flex items-center justify-between">
              <span className="text-xs text-sky-300">{feedback ?? ""}</span>
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="rounded-md bg-sky-500 px-4 py-2 text-sm font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
              >
                Provision User
              </button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Provisioned Accounts</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {usersQuery.data?.items.map((u) => (
            <div
              key={u.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--border)] bg-[#0c0f15] px-4 py-3 text-sm"
            >
              <div>
                <div className="font-medium text-slate-100">{u.display_name}</div>
                <div className="font-mono text-xs text-slate-400">{u.email}</div>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant="default">{u.role}</Badge>
                <Badge variant={u.status === "active" ? "success" : "danger"}>
                  {u.status}
                </Badge>
                {u.id !== meQuery.data?.user.id && (
                  <button
                    type="button"
                    onClick={() =>
                      toggleStatusMutation.mutate({
                        userId: u.id,
                        status: u.status === "active" ? "suspended" : "active",
                      })
                    }
                    className="rounded border border-[var(--border)] px-2.5 py-1 text-xs text-slate-300 hover:border-slate-500"
                  >
                    {u.status === "active" ? "Suspend" : "Activate"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
