"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ProtectedLayout } from "@/components/protected-layout";
import {
  createSubject,
  getDashboard,
  getProfile,
  getSubjects,
  searchNotes,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function DashboardPage() {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const [subjectName, setSubjectName] = useState("");
  const [subjectCode, setSubjectCode] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [activeSearch, setActiveSearch] = useState("");

  const profile = useQuery({
    queryKey: ["profile"],
    queryFn: () => getProfile(token!),
    enabled: Boolean(token),
  });
  const subjects = useQuery({
    queryKey: ["subjects"],
    queryFn: () => getSubjects(token!),
    enabled: Boolean(token),
  });
  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => getDashboard(token!),
    enabled: Boolean(token),
  });
  const results = useQuery({
    queryKey: ["search", activeSearch],
    queryFn: () => searchNotes(token!, activeSearch),
    enabled: Boolean(token && activeSearch),
  });
  const create = useMutation({
    mutationFn: () =>
      createSubject(token!, {
        name: subjectName.trim(),
        code: subjectCode.trim(),
        color: "#176b55",
      }),
    onSuccess: async () => {
      setSubjectName("");
      setSubjectCode("");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["subjects"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
    },
  });
  function submitSubject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    create.mutate();
  }

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setActiveSearch(searchTerm.trim());
  }

  return (
    <ProtectedLayout>
      <div className="mx-auto max-w-6xl">
        <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="eyebrow">YOUR STUDY SPACE</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">A little more focus.</h1>
            <p className="mt-2 text-muted">{profile.data ? `Welcome back, ${profile.data.full_name}.` : "Everything you need for a good study session, together."}</p>
          </div>
          <div className="rounded-2xl bg-mint px-4 py-3 text-sm font-medium text-forest">One step at a time.</div>
        </header>

        {dashboard.isLoading ? <p className="text-muted">Loading your dashboard...</p> : dashboard.error ? <p className="error-message">{dashboard.error.message}</p> : (
          <section className="grid gap-4 sm:grid-cols-3">
            <StatCard label="Subjects" value={dashboard.data?.subject_count ?? 0} helper="Your courses, in one place" />
            <StatCard label="Study notes" value={dashboard.data?.note_count ?? 0} helper="Ideas worth keeping" />
            <StatCard label="Upcoming" value={dashboard.data?.upcoming_deadline_count ?? 0} helper="Deadlines on your horizon" />
          </section>
        )}

        <section className="mt-10 grid gap-8 xl:grid-cols-[1.4fr_0.8fr]">
          <div id="subjects">
            <div className="mb-4 flex items-center justify-between gap-4">
              <div><p className="eyebrow">YOUR COURSES</p><h2 className="mt-1 text-xl font-semibold">My subjects</h2></div>
              <span className="text-sm text-muted">{subjects.data?.total ?? 0} total</span>
            </div>
            {subjects.isLoading ? <p className="py-5 text-muted">Loading subjects...</p> : subjects.error ? <p className="error-message">{subjects.error.message}</p> : (subjects.data?.items.length ?? 0) === 0 ? (
              <div className="empty-card"><p className="font-medium">Your first subject starts here.</p><p className="mt-1 text-sm text-muted">Add a course to keep its notes and deadlines together.</p></div>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {subjects.data?.items.map((subject) => (
                  <Link key={subject.id} href={`/subjects/${subject.id}`} className="subject-card group">
                    <span className="mb-5 block h-1.5 w-12 rounded-full" style={{ backgroundColor: subject.color }} />
                    <p className="font-semibold group-hover:text-forest">{subject.name}</p>
                    <p className="mt-1 text-sm text-muted">{subject.code || "Open subject"}<span className="float-right text-lg leading-4">&gt;</span></p>
                  </Link>
                ))}
              </div>
            )}
            <form onSubmit={submitSubject} className="panel mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
              <input className="input" aria-label="Subject name" placeholder="New subject name" required value={subjectName} onChange={(event) => setSubjectName(event.target.value)} />
              <input className="input" aria-label="Course code" placeholder="Course code (optional)" value={subjectCode} onChange={(event) => setSubjectCode(event.target.value)} />
              <button className="button-primary" disabled={create.isPending}>{create.isPending ? "Adding..." : "Add subject"}</button>
              {create.error && <p className="error-message sm:col-span-3">{create.error.message}</p>}
            </form>
          </div>

          <div className="space-y-8">
            <section>
              <p className="eyebrow">COMING UP</p><h2 className="mb-4 mt-1 text-xl font-semibold">Your next steps</h2>
              {dashboard.isLoading ? <p className="text-muted">Loading deadlines...</p> : (dashboard.data?.upcoming_deadlines.length ?? 0) === 0 ? (
                <div className="empty-card"><p className="font-medium">Nothing due just yet.</p><p className="mt-1 text-sm text-muted">Add a deadline inside a subject to see it here.</p></div>
              ) : <div className="space-y-2">{dashboard.data?.upcoming_deadlines.map((deadline) => (
                <Link href={`/subjects/${deadline.subject_id}`} key={deadline.id} className="deadline-row">
                  <span className="min-w-0"><span className="block truncate font-medium">{deadline.title}</span><span className="mt-1 block text-xs text-muted">{deadline.subject_name} · {deadline.type}</span></span>
                  <time className="shrink-0 text-right text-sm font-medium text-forest">{new Date(deadline.due_date).toLocaleDateString(undefined, { month: "short", day: "numeric" })}</time>
                </Link>
              ))}</div>}
            </section>
            <section>
              <p className="eyebrow">FIND A NOTE</p><h2 className="mb-4 mt-1 text-xl font-semibold">Search your notes</h2>
              <form onSubmit={submitSearch} className="flex gap-2">
                <input className="input min-w-0" placeholder="Try a topic or keyword..." value={searchTerm} onChange={(event) => setSearchTerm(event.target.value)} />
                <button className="button-secondary" type="submit">Search</button>
              </form>
              {results.isFetching && <p className="mt-3 text-sm text-muted">Searching...</p>}
              {results.error && <p className="mt-3 text-sm text-rose-700">{results.error.message}</p>}
              {results.data && <div className="mt-3 space-y-2">{results.data.items.map((note) => (
                <Link key={note.id} href={`/subjects/${note.subject_id}`} className="search-result"><span className="block font-medium">{note.title}</span><span className="mt-1 block text-xs text-muted">{note.subject_name}</span></Link>
              ))}{results.data.total === 0 && <p className="text-sm text-muted">No matching notes yet.</p>}</div>}
            </section>
          </div>
        </section>
      </div>
    </ProtectedLayout>
  );
}

function StatCard({ label, value, helper }: { label: string; value: number; helper: string }) {
  return <div className="stat-card"><p className="text-sm font-medium text-muted">{label}</p><p className="mt-3 text-3xl font-semibold tracking-tight">{value}</p><p className="mt-2 text-xs text-muted">{helper}</p></div>;
}
