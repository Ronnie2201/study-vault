"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";

export default function HomePage() {
  const { ready, token } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (ready) router.replace(token ? "/dashboard" : "/login");
  }, [ready, token, router]);

  return <div className="grid min-h-screen place-items-center text-muted">Loading StudyVault...</div>;
}
