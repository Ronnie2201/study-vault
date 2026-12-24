"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { logout } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export function ProtectedLayout({ children }: { children: ReactNode }) {
  const { ready, token, signOut } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [signOutError, setSignOutError] = useState("");
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    if (ready && !token) router.replace("/login");
  }, [ready, token, router]);

  if (!ready || !token) {
    return (
      <div className="grid min-h-screen place-items-center text-muted">
        Loading StudyVault...
      </div>
    );
  }

  async function handleSignOut() {
    setSignOutError("");
    setSigningOut(true);
    try {
      await logout();
      signOut();
      router.replace("/login");
    } catch (cause) {
      setSignOutError(
        cause instanceof Error ? cause.message : "Unable to sign out.",
      );
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[240px_1fr]">
      <aside className="app-sidebar border-b border-line px-5 py-4 lg:min-h-screen lg:border-b-0 lg:border-r lg:px-6 lg:py-8">
        <Link href="/dashboard" className="flex items-center gap-3 font-semibold text-white">
          <span className="grid h-10 w-10 place-items-center rounded-2xl bg-white text-lg text-forest">S</span>
          <span className="text-lg tracking-tight">StudyVault</span>
        </Link>
        <nav className="mt-7 flex flex-wrap gap-2 lg:flex-col">
          <Link className={`nav-link ${pathname === "/dashboard" ? "nav-link-active" : ""}`} href="/dashboard">Overview</Link>
          <Link className={`nav-link ${pathname.startsWith("/subjects") ? "nav-link-active" : ""}`} href="/dashboard#subjects">My subjects</Link>
          <Link className={`nav-link ${pathname === "/library" ? "nav-link-active" : ""}`} href="/library">PDF library</Link>
          <Link className={`nav-link ${pathname === "/profile" ? "nav-link-active" : ""}`} href="/profile">Profile</Link>
        </nav>
        <button
          className="sidebar-signout mt-4 rounded-xl px-3 py-2 text-sm font-medium lg:mt-8"
          disabled={signingOut}
          onClick={() => void handleSignOut()}
        >
          {signingOut ? "Signing out..." : "Sign out"}
        </button>
        {signOutError && <p role="alert" className="mt-2 text-sm text-rose-700">{signOutError}</p>}
      </aside>
      <main className="min-w-0 px-4 py-6 sm:px-7 lg:px-10 lg:py-9">{children}</main>
    </div>
  );
}
