"use client";

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useSyncExternalStore,
} from "react";
import type { ReactNode } from "react";

type AuthContextValue = {
  token: string | null;
  ready: boolean;
  signIn: (token: string) => void;
  signOut: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);
const AUTH_STORAGE_KEY = "studyvault_token";
const AUTH_CHANGE_EVENT = "studyvault-auth-change";

export function getPostAuthPath() {
  const nextPath = new URLSearchParams(window.location.search).get("next");
  if (
    nextPath?.startsWith("/") &&
    !nextPath.startsWith("//") &&
    !nextPath.includes("\\") &&
    nextPath !== "/login" &&
    nextPath !== "/register"
  ) {
    return nextPath;
  }
  return "/dashboard";
}

function subscribeToAuth(callback: () => void) {
  window.addEventListener(AUTH_CHANGE_EVENT, callback);
  return () => window.removeEventListener(AUTH_CHANGE_EVENT, callback);
}

function subscribeToHydration() {
  return () => {};
}

function getTokenSnapshot() {
  return window.localStorage.getItem(AUTH_STORAGE_KEY);
}

function getReadySnapshot() {
  return true;
}

function getServerTokenSnapshot() {
  return null;
}

function getServerReadySnapshot() {
  return false;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const token = useSyncExternalStore(
    subscribeToAuth,
    getTokenSnapshot,
    getServerTokenSnapshot,
  );
  const ready = useSyncExternalStore(
    subscribeToHydration,
    getReadySnapshot,
    getServerReadySnapshot,
  );

  const signIn = useCallback((value: string) => {
    window.localStorage.setItem(AUTH_STORAGE_KEY, value);
    window.dispatchEvent(new Event(AUTH_CHANGE_EVENT));
  }, []);

  const signOut = useCallback(() => {
    window.localStorage.removeItem(AUTH_STORAGE_KEY);
    window.dispatchEvent(new Event(AUTH_CHANGE_EVENT));
  }, []);

  const value = useMemo(
    () => ({ token, ready, signIn, signOut }),
    [token, ready, signIn, signOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
