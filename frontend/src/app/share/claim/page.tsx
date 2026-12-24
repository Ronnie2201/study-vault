"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { uploadPersonalPDF } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const STAGED_TOKEN_KEY = "studyvault_staged_share";

export default function ShareClaimPage() {
  const { ready, token } = useAuth();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [shareToken, setShareToken] = useState("");
  const [initialized, setInitialized] = useState(false);
  const [retry, setRetry] = useState(0);
  const [status, setStatus] = useState("Preparing your shared PDF...");
  const [error, setError] = useState("");
  const attemptedToken = useRef("");

  useEffect(() => {
    const fromFragment = window.location.hash.slice(1);
    const stagedToken = /^[a-f0-9]{64}$/.test(fromFragment)
      ? fromFragment
      : window.sessionStorage.getItem(STAGED_TOKEN_KEY) ?? "";
    if (/^[a-f0-9]{64}$/.test(stagedToken)) {
      window.sessionStorage.setItem(STAGED_TOKEN_KEY, stagedToken);
      window.history.replaceState(null, "", window.location.pathname);
      setShareToken(stagedToken);
    } else {
      setStatus("No shared PDF was found.");
      setError("Share a PDF to StudyVault again to add it to your inbox.");
    }
    setInitialized(true);
  }, []);

  useEffect(() => {
    if (!initialized || !ready) return;
    if (!token) {
      router.replace("/login?next=%2Fshare%2Fclaim");
      return;
    }
    if (!shareToken || attemptedToken.current === shareToken) return;
    attemptedToken.current = shareToken;
    setError("");
    const accessToken = token;

    async function importSharedPDF() {
      try {
        setStatus("Adding the PDF to your private inbox...");
        const response = await fetch("/api/share/file", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token: shareToken }),
          cache: "no-store",
        });
        if (!response.ok) {
          const body = (await response.json().catch(() => null)) as
            | { detail?: string }
            | null;
          throw new Error(body?.detail ?? `Unable to retrieve the shared PDF (${response.status}).`);
        }
        const filename = decodeURIComponent(
          response.headers.get("X-StudyVault-Filename") ?? "shared.pdf",
        );
        const file = new File([await response.blob()], filename, {
          type: "application/pdf",
        });
        const uploaded = await uploadPersonalPDF(accessToken, file);
        const cleanup = await fetch("/api/share/file", {
          method: "DELETE",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token: shareToken }),
          cache: "no-store",
        });
        if (!cleanup.ok) {
          throw new Error(
            "The PDF was added, but temporary share cleanup failed. The staged copy will expire automatically.",
          );
        }
        window.sessionStorage.removeItem(STAGED_TOKEN_KEY);
        await Promise.all([
          queryClient.invalidateQueries({ queryKey: ["personal-pdf-inbox"] }),
          queryClient.invalidateQueries({ queryKey: ["subject-personal-pdfs"] }),
        ]);
        setStatus(
          uploaded.subject_id
            ? "PDF added and matched to one of your subjects."
            : uploaded.suggested_subject_id
              ? "PDF added. A likely subject is ready for your confirmation."
              : "PDF added to your private inbox.",
        );
        setShareToken("");
      } catch (cause) {
        attemptedToken.current = "";
        setError(cause instanceof Error ? cause.message : "Unable to add this PDF.");
      }
    }

    void importSharedPDF();
  }, [initialized, queryClient, ready, retry, router, shareToken, token]);

  return (
      <main className="min-h-screen bg-paper px-5 py-12">
        <section className="mx-auto max-w-xl rounded-2xl border border-line bg-white p-6 shadow-sm">
        <p className="eyebrow">MOBILE PDF SHARE</p>
        <h1 className="mt-2 text-3xl font-semibold">Add to your StudyVault</h1>
        <p className="mt-3 text-muted">{status}</p>
        {error && (
          <div className="mt-4 space-y-3">
            <p role="alert" className="error-message">{error}</p>
            {shareToken && (
              <button
                className="button-primary"
                onClick={() => setRetry((value) => value + 1)}
              >
                Try again
              </button>
            )}
          </div>
        )}
        <Link className="button-secondary mt-6 inline-flex" href="/library">
          Open your PDF library
        </Link>
        </section>
      </main>
  );
}
