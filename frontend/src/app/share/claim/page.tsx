"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { uploadPersonalPDF } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const STAGED_TOKEN_KEY = "studyvault_staged_share";
const SHARE_TOKEN_CHANGE_EVENT = "studyvault-share-token-change";

function getStagedShareToken() {
  const fromFragment = window.location.hash.slice(1);
  const stagedToken = /^[a-f0-9]{64}$/.test(fromFragment)
    ? fromFragment
    : window.sessionStorage.getItem(STAGED_TOKEN_KEY) ?? "";
  return /^[a-f0-9]{64}$/.test(stagedToken) ? stagedToken : "";
}

function subscribeToStagedShareToken(callback: () => void) {
  window.addEventListener(SHARE_TOKEN_CHANGE_EVENT, callback);
  return () => window.removeEventListener(SHARE_TOKEN_CHANGE_EVENT, callback);
}

function getServerShareToken() {
  return "";
}

export default function ShareClaimPage() {
  const { ready, token } = useAuth();
  const router = useRouter();
  const queryClient = useQueryClient();
  const shareToken = useSyncExternalStore(
    subscribeToStagedShareToken,
    getStagedShareToken,
    getServerShareToken,
  );
  const [retry, setRetry] = useState(0);
  const [status, setStatus] = useState("Preparing your shared PDF...");
  const [error, setError] = useState("");
  const [importComplete, setImportComplete] = useState(false);
  const attemptedToken = useRef("");

  useEffect(() => {
    const fromFragment = window.location.hash.slice(1);
    if (!/^[a-f0-9]{64}$/.test(fromFragment)) return;
    window.sessionStorage.setItem(STAGED_TOKEN_KEY, fromFragment);
    window.history.replaceState(null, "", window.location.pathname);
    window.dispatchEvent(new Event(SHARE_TOKEN_CHANGE_EVENT));
  }, []);

  useEffect(() => {
    if (!ready) return;
    if (!token) {
      router.replace("/login?next=%2Fshare%2Fclaim");
      return;
    }
    if (!shareToken || attemptedToken.current === shareToken) return;
    attemptedToken.current = shareToken;
    const accessToken = token;

    async function importSharedPDF() {
      setError("");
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
        window.dispatchEvent(new Event(SHARE_TOKEN_CHANGE_EVENT));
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
        setImportComplete(true);
      } catch (cause) {
        attemptedToken.current = "";
        setError(cause instanceof Error ? cause.message : "Unable to add this PDF.");
      }
    }

    void importSharedPDF();
  }, [queryClient, ready, retry, router, shareToken, token]);

  const missingShare = ready && !shareToken && !importComplete;

  return (
      <main className="min-h-screen bg-paper px-5 py-12">
        <section className="mx-auto max-w-xl rounded-2xl border border-line bg-white p-6 shadow-sm">
        <p className="eyebrow">MOBILE PDF SHARE</p>
        <h1 className="mt-2 text-3xl font-semibold">Add to your StudyVault</h1>
        <p className="mt-3 text-muted">
          {missingShare ? "No shared PDF was found." : status}
        </p>
        {(error || missingShare) && (
          <div className="mt-4 space-y-3">
            <p role="alert" className="error-message">
              {error || "Share a PDF to StudyVault again to add it to your inbox."}
            </p>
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
