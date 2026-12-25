"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { requestPasswordReset } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const result = await requestPasswordReset(email);
      setMessage(result.message);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Unable to request a password reset.",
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
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">Reset your password.</h1>
        <p className="mt-2 text-sm leading-6 text-muted">
          Enter the email address on your account and we&apos;ll send a reset link if it exists.
        </p>
        <form onSubmit={submit} className="mt-8 space-y-4">
          <label className="field-label">
            Email
            <input
              autoComplete="email"
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>
          {error && <p role="alert" className="error-message">{error}</p>}
          {message && <p role="status" className="text-sm leading-6 text-forest">{message}</p>}
          <button className="button-primary w-full" disabled={busy}>
            {busy ? "Sending..." : "Send reset link"}
          </button>
        </form>
        <p className="mt-6 text-center text-sm text-muted">
          Remembered it?{" "}
          <Link href="/login" className="font-semibold text-forest">Sign in</Link>
        </p>
      </section>
    </main>
  );
}
