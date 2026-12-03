"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AuthCard } from "@/components/Brand";
import { Alert, Button, Field, Input, Loading } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Me } from "@/lib/types";

export default function ChangePasswordPage() {
  const router = useRouter();
  const { me, loading, setMe, logout } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!loading && !me) router.replace("/login");
  }, [loading, me, router]);

  if (loading || !me) return <Loading />;

  const forced = me.must_change_password;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (next !== repeat) {
      setError("The new passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const user = await api<Me>("/auth/change-password", { body: { current_password: current, new_password: next } });
      setMe(user);
      router.replace("/dashboard");
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <AuthCard
      title={forced ? "Set your own password" : "Change password"}
      subtitle={forced ? "You signed in with a temporary password. Choose a new one to continue." : undefined}
    >
      <form onSubmit={submit} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <Field label={forced ? "Temporary password" : "Current password"}>
          <Input type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} />
        </Field>
        <Field label="New password" hint="At least 8 characters, with letters and numbers or symbols.">
          <Input type="password" autoComplete="new-password" required minLength={8} value={next} onChange={(e) => setNext(e.target.value)} />
        </Field>
        <Field label="Repeat new password">
          <Input type="password" autoComplete="new-password" required value={repeat} onChange={(e) => setRepeat(e.target.value)} />
        </Field>
        <Button type="submit" className="w-full" loading={busy}>
          Save password
        </Button>
        <div className="flex justify-between text-sm">
          {!forced && (
            <button type="button" className="text-brand-800 hover:underline" onClick={() => router.back()}>
              Cancel
            </button>
          )}
          <button
            type="button"
            className="ml-auto text-slate-500 hover:underline"
            onClick={async () => {
              await logout();
              router.replace("/login");
            }}
          >
            Sign out
          </button>
        </div>
      </form>
    </AuthCard>
  );
}
