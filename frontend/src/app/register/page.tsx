"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { StudyProfileFields } from "@/components/study-profile-fields";
import type { StudyProfileFormValue } from "@/components/study-profile-fields";
import { getPostAuthPath, useAuth } from "@/lib/auth";
import { getStudyFields, register } from "@/lib/api";

const EMPTY_STUDY_PROFILE: StudyProfileFormValue = {
  fields_of_study: [],
  study_level: "",
  study_year: "",
  institution: "",
  interests: "",
};

function RegisterPageContent() {
  const { ready, token, signIn } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const postAuthPath = getPostAuthPath(searchParams.get("next"));
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [studyProfile, setStudyProfile] = useState(EMPTY_STUDY_PROFILE);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const studyFields = useQuery({
    queryKey: ["study-fields"],
    queryFn: getStudyFields,
  });

  useEffect(() => {
    if (ready && token) router.replace(postAuthPath);
  }, [ready, token, router, postAuthPath]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (!studyProfile.fields_of_study.length) {
      setError("Choose at least one field of study to personalize your courses.");
      return;
    }
    setBusy(true);
    try {
      const result = await register(fullName, email, password, {
        fields_of_study: studyProfile.fields_of_study,
        study_level: studyProfile.study_level || null,
        study_year: studyProfile.study_year
          ? Number(studyProfile.study_year)
          : null,
        institution: studyProfile.institution.trim() || null,
        interests: studyProfile.interests
          .split(",")
          .map((interest) => interest.trim())
          .filter(Boolean),
      });
      signIn(result.access_token);
      router.replace(postAuthPath);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to create account.");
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
        <p className="eyebrow">YOUR STUDY SPACE</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">Start with a clear desk.</h1>
        <p className="mt-2 text-sm leading-6 text-muted">Create your account and gather everything you need to learn.</p>
        <form onSubmit={submit} className="mt-8 space-y-4">
          <label className="field-label">Full name<input autoComplete="name" required minLength={2} value={fullName} onChange={(event) => setFullName(event.target.value)} /></label>
          <label className="field-label">Email<input autoComplete="email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
          <div className="field-label">
            <label htmlFor="register-password">Password</label>
            <div className="password-entry">
              <input
                id="register-password"
                autoComplete="new-password"
                type={showPassword ? "text" : "password"}
                required
                minLength={8}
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
            <span className="mt-1 block text-xs font-normal text-muted">
              At least 8 characters, with one uppercase letter and one number.
            </span>
          </div>
          {studyFields.isError && (
            <p role="alert" className="error-message">
              {studyFields.error.message}
            </p>
          )}
          {studyFields.data && (
            <StudyProfileFields
              value={studyProfile}
              fields={studyFields.data}
              onChange={setStudyProfile}
            />
          )}
          {error && <p role="alert" className="error-message">{error}</p>}
          <button
            className="button-primary w-full"
            disabled={busy || studyFields.isLoading || studyFields.isError}
          >
            {busy ? "Creating account..." : "Create account"}
          </button>
        </form>
        <p className="mt-6 text-center text-sm text-muted">Already have an account? <Link href={`/login?next=${encodeURIComponent(postAuthPath)}`} className="font-semibold text-forest">Sign in</Link></p>
      </section>
    </main>
  );
}

export default function RegisterPage() {
  return (
    <Suspense
      fallback={
        <main className="auth-shell">
          <section className="auth-card">
            <p className="text-sm text-muted">Loading registration...</p>
          </section>
        </main>
      }
    >
      <RegisterPageContent />
    </Suspense>
  );
}
