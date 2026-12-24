"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { queryKeys } from "@/lib/queries";

export default function LoginPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await quantApiClient.login({ email, password });
      await queryClient.invalidateQueries({ queryKey: queryKeys.authMe });
      router.push("/");
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError("Unable to reach Quant AI API.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="w-full max-w-sm space-y-6">
      <div className="space-y-1.5">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded bg-ink text-xs font-semibold text-canvas">
            Q
          </span>
          <span className="text-sm font-semibold text-ink">Quant AI</span>
        </div>
        <h1 className="pt-2 text-2xl font-semibold tracking-tight text-ink">
          Private Access Sign-In
        </h1>
        <p className="text-sm text-ink-2">
          Quant AI is a private research desk. Public registration is disabled.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-1.5">
          <label htmlFor="email" className="block text-xs font-medium text-ink-2">
            Email
          </label>
          <input
            id="email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-md border border-line-strong bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-accent focus:outline-none"
            placeholder="owner@example.in"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="password" className="block text-xs font-medium text-ink-2">
            Password
          </label>
          <input
            id="password"
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-md border border-line-strong bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-accent focus:outline-none"
          />
        </div>

        {error ? (
          <div
            role="alert"
            className="rounded-md border border-neg/40 bg-neg/10 px-3 py-2 text-xs text-neg"
          >
            {error}
          </div>
        ) : null}

        <Button type="submit" variant="primary" disabled={submitting} className="w-full h-9">
          {submitting ? "Signing in..." : "Sign in"}
        </Button>
      </form>

      <p className="text-xs text-ink-muted">
        Owner-provisioned access only. Manual execution — no live order placement.
      </p>
    </div>
  );
}
