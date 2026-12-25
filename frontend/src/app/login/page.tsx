"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { getPostAuthPath, useAuth } from "@/lib/auth";
import { login } from "@/lib/api";

export default function LoginPage() {
  const { ready, token, signIn } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [postAuthPath, setPostAuthPath] = useState("/dashboard");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const destination = getPostAuthPath();
    setPostAuthPath(destination);
    if (ready && token) router.replace(destination);
  }, [ready, token, router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const result = await login(email, password);
      signIn(result.access_token);
      router.replace(getPostAuthPath());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to sign in.");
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
        <p className="eyebrow">WELCOME BACK</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">Make room to learn.</h1>
        <p className="mt-2 text-sm leading-6 text-muted">Your notes, subjects, and next steps in one quiet space.</p>
        <form onSubmit={submit} className="mt-8 space-y-4">
          <label className="field-label">Email<input autoComplete="email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
          <div className="field-label">
            <label htmlFor="login-password">Password</label>
            <div className="password-entry">
              <input
                id="login-password"
                autoComplete="current-password"
                type={showPassword ? "text" : "password"}
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <button
                type="button"
                className="password-toggle"
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                onClick={() => setShowPassword((visible) => !visible)}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>
          <p className="-mt-2 text-right text-sm">
            <Link href="/forgot-password" className="font-semibold text-forest">
              Forgot password?
            </Link>
          </p>
          {error && <p role="alert" className="error-message">{error}</p>}
          <button className="button-primary w-full" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
        </form>
        <p className="mt-6 text-center text-sm text-muted">New here? <Link href={`/register?next=${encodeURIComponent(postAuthPath)}`} className="font-semibold text-forest">Create an account</Link></p>
      </section>
    </main>
  );
}
