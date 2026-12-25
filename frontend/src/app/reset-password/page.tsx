"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useEffect, useState } from "react";
import { confirmPasswordReset } from "@/lib/api";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const [token] = useState(() => searchParams.get("token") ?? "");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const currentUrl = new URL(window.location.href);
    currentUrl.searchParams.delete("token");
    window.history.replaceState(
      {},
      "",
      `${currentUrl.pathname}${currentUrl.search}${currentUrl.hash}`,
    );
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (password !== confirmation) {
      setError("The passwords do not match.");
      return;
    }

    setBusy(true);
    try {
      const result = await confirmPasswordReset(token, password);
      setMessage(result.message);
      setPassword("");
      setConfirmation("");
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Unable to reset your password.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-shell">
      <section className="auth-card">
        <Link href="/" className="mb-8 flex items-center gap-3 font-semibold">
          <span className="grid h-10 w-10 place-items-center rounded-2xl bg-forest text-lg text-white">S</span>
          <span className="text-lg">StudyVault</span>
        </Link>
        <p className="eyebrow">ACCOUNT RECOVERY</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">Choose a new password.</h1>
        {!token ? (
          <div className="mt-6 space-y-4">
            <p role="alert" className="error-message">
              This reset link is missing or invalid. Request a new one to continue.
            </p>
            <Link href="/forgot-password" className="button-primary inline-flex">
              Request a new link
            </Link>
          </div>
        ) : message ? (
          <div className="mt-6 space-y-4">
            <p role="status" className="text-sm leading-6 text-forest">{message}</p>
            <Link href="/login" className="button-primary inline-flex">
              Sign in
            </Link>
          </div>
        ) : (
          <form onSubmit={submit} className="mt-8 space-y-4">
            <label className="field-label">
              New password
              <input
                autoComplete="new-password"
                type="password"
                minLength={8}
                maxLength={72}
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>
            <label className="field-label">
              Confirm new password
              <input
                autoComplete="new-password"
                type="password"
                minLength={8}
                maxLength={72}
                required
                value={confirmation}
                onChange={(event) => setConfirmation(event.target.value)}
              />
            </label>
            <p className="text-xs leading-5 text-muted">
              Use at least 8 characters, including one uppercase letter and one number.
            </p>
            {error && <p role="alert" className="error-message">{error}</p>}
            <button className="button-primary w-full" disabled={busy}>
              {busy ? "Saving..." : "Update password"}
            </button>
          </form>
        )}
        <p className="mt-6 text-center text-sm text-muted">
          <Link href="/login" className="font-semibold text-forest">Back to sign in</Link>
        </p>
      </section>
    </main>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense
      fallback={
        <main className="auth-shell">
          <section className="auth-card">
            <p className="text-sm text-muted">Loading password reset...</p>
          </section>
        </main>
      }
    >
      <ResetPasswordForm />
    </Suspense>
  );
}
