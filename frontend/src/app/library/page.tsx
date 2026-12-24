"use client";

import { ChangeEvent, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ProtectedLayout } from "@/components/protected-layout";
import { PdfReaderDialog } from "@/components/pdf-reader-dialog";
import {
  assignPersonalPDF,
  createNote,
  deletePersonalPDF,
  getLibraryPDF,
  getLibraryPDFProgress,
  getLibraryPDFs,
  getPersonalPDF,
  getPersonalPDFInbox,
  getPersonalPDFProgress,
  getProfile,
  getSubjects,
  linkAllMatchedLibraryPDFs,
  linkLibraryPDF,
  saveLibraryPDFProgress,
  savePersonalPDFProgress,
  unlinkLibraryPDF,
  uploadPersonalPDF,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { LibraryPDF, PersonalPDF } from "@/lib/types";

type LibraryView = "subjects" | "fields" | "all";
type PDFResource =
  | { kind: "library"; id: string }
  | { kind: "personal"; id: number };

export default function LibraryPage() {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const [view, setView] = useState<LibraryView>("subjects");
  const [search, setSearch] = useState("");
  const [activePDF, setActivePDF] = useState<
    | {
        title: string;
        url: string;
        resource: PDFResource;
        source?: { library_pdf_id?: string; personal_pdf_id?: number };
        subjectId?: number;
        linkedSubjectIds: number[];
        suggestedSubjectId?: number;
        initialPage: number;
        unlinkedMessage?: string;
      }
    | undefined
  >();
  const [openingPDF, setOpeningPDF] = useState<string>();
  const [error, setError] = useState("");
  const [selectedLibrarySubjectIds, setSelectedLibrarySubjectIds] = useState<
    Record<string, string>
  >({});
  const [selectedInboxSubjectIds, setSelectedInboxSubjectIds] = useState<
    Record<number, string>
  >({});
  const [managingLinksFor, setManagingLinksFor] = useState<string>();

  const library = useQuery({
    queryKey: ["library-pdfs"],
    queryFn: () => getLibraryPDFs(token!),
    enabled: Boolean(token),
  });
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
  const inbox = useQuery({
    queryKey: ["personal-pdf-inbox"],
    queryFn: () => getPersonalPDFInbox(token!),
    enabled: Boolean(token),
  });

  async function refreshPDFs() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["library-pdfs"] }),
      queryClient.invalidateQueries({ queryKey: ["personal-pdf-inbox"] }),
      queryClient.invalidateQueries({ queryKey: ["subject-personal-pdfs"] }),
    ]);
  }

  const upload = useMutation({
    mutationFn: (file: File) => uploadPersonalPDF(token!, file),
    onSuccess: refreshPDFs,
  });
  const assign = useMutation({
    mutationFn: ({ pdf, subjectId }: { pdf: number; subjectId: number }) =>
      assignPersonalPDF(token!, pdf, subjectId),
    onSuccess: refreshPDFs,
  });
  const remove = useMutation({
    mutationFn: (pdf: number) => deletePersonalPDF(token!, pdf),
    onSuccess: refreshPDFs,
  });
  const linkShared = useMutation({
    mutationFn: ({ pdfId, subjectId }: { pdfId: string; subjectId: number }) =>
      linkLibraryPDF(token!, subjectId, pdfId),
    onSuccess: refreshPDFs,
  });
  const unlinkShared = useMutation({
    mutationFn: ({ pdfId, subjectId }: { pdfId: string; subjectId: number }) =>
      unlinkLibraryPDF(token!, subjectId, pdfId),
    onSuccess: refreshPDFs,
  });
  const linkMatched = useMutation({
    mutationFn: () => linkAllMatchedLibraryPDFs(token!),
    onSuccess: refreshPDFs,
  });

  const activePDFUrl = activePDF?.url;
  useEffect(
    () => () => {
      if (activePDFUrl) URL.revokeObjectURL(activePDFUrl);
    },
    [activePDFUrl],
  );

  const studyFields = new Set(profile.data?.fields_of_study ?? []);
  const subjectItems = subjects.data?.items ?? [];
  const query = search.trim().toLocaleLowerCase();
  const subjectFiles = (library.data ?? []).filter(
    (file) =>
      file.matched_subjects.length > 0 || file.linked_subject_ids.length > 0,
  );
  const fieldFiles = (library.data ?? []).filter((file) =>
    file.matched_fields.some((field) => studyFields.has(field)),
  );
  const unmatchedSuggestionCount = (library.data ?? []).reduce(
    (count, file) =>
      count +
      file.matched_subject_ids.filter(
        (id) => !file.linked_subject_ids.includes(id),
      ).length,
    0,
  );
  const filteredFiles = (library.data ?? []).filter((file) => {
    const linkedNames = file.linked_subject_ids
      .map((id) => subjectItems.find((subject) => subject.id === id)?.name ?? "")
      .join(" ");
    const searchable = `${file.filename} ${file.matched_subjects.join(" ")} ${file.matched_fields.join(" ")} ${linkedNames}`.toLocaleLowerCase();
    const inView =
      view === "all" ||
      (view === "subjects" &&
        (file.matched_subjects.length > 0 || file.linked_subject_ids.length > 0)) ||
      (view === "fields" &&
        file.matched_fields.some((field) => studyFields.has(field)));
    return inView && (!query || searchable.includes(query));
  });

  async function openPDF(file: LibraryPDF) {
    setError("");
    setOpeningPDF(file.id);
    try {
      const [blob, progress] = await Promise.all([
        getLibraryPDF(token!, file.id),
        getLibraryPDFProgress(token!, file.id),
      ]);
      const subjectId = file.linked_subject_ids[0];
      setActivePDF({
        title: file.filename,
        url: URL.createObjectURL(blob),
        resource: { kind: "library", id: file.id },
        source: subjectId ? { library_pdf_id: file.id } : undefined,
        subjectId,
        linkedSubjectIds: file.linked_subject_ids,
        suggestedSubjectId: file.matched_subject_ids.find(
          (id) => !file.linked_subject_ids.includes(id),
        ),
        initialPage: progress.page_number,
        unlinkedMessage:
          "Link this shared PDF to one of your subjects before saving notes alongside it.",
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to open this PDF.");
    } finally {
      setOpeningPDF(undefined);
    }
  }

  async function openPersonalPDF(file: PersonalPDF) {
    setError("");
    setOpeningPDF(`personal-${file.id}`);
    try {
      const [blob, progress] = await Promise.all([
        getPersonalPDF(token!, file.id),
        getPersonalPDFProgress(token!, file.id),
      ]);
      setActivePDF({
        title: file.filename,
        url: URL.createObjectURL(blob),
        resource: { kind: "personal", id: file.id },
        source: file.subject_id ? { personal_pdf_id: file.id } : undefined,
        subjectId: file.subject_id ?? undefined,
        linkedSubjectIds: file.subject_id ? [file.subject_id] : [],
        suggestedSubjectId: file.suggested_subject_id ?? undefined,
        initialPage: progress.page_number,
        unlinkedMessage:
          "Assign this private PDF to one of your subjects before saving notes alongside it.",
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to open this PDF.");
    } finally {
      setOpeningPDF(undefined);
    }
  }

  function onPersonalFileSelected(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) upload.mutate(file);
    event.target.value = "";
  }

  function downloadPDF() {
    if (!activePDF) return;
    const link = document.createElement("a");
    link.href = activePDF.url;
    link.download = activePDF.title;
    link.click();
  }

  return (
    <ProtectedLayout>
      <div className="mx-auto max-w-6xl">
        <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="eyebrow">SHARED STUDY MATERIALS</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">
              PDF library
            </h1>
            <p className="mt-2 text-muted">
              Browse course materials and read them without leaving StudyVault.
            </p>
          </div>
          <button
            className="button-secondary"
            onClick={() => void library.refetch()}
            disabled={library.isFetching}
          >
            {library.isFetching ? "Refreshing..." : "Refresh library"}
          </button>
        </header>

        <p className="mb-5 rounded-xl bg-mint px-4 py-3 text-sm text-forest">
          New PDFs in the library folder appear when you refresh. Include a
          course name in the filename or place the file in a course-named
          subfolder for automatic matching.
        </p>

        {error && <p role="alert" className="mb-4 error-message">{error}</p>}
        {library.isLoading ? (
          <p className="text-muted">Loading PDFs...</p>
        ) : library.error ? (
          <p role="alert" className="error-message">{library.error.message}</p>
        ) : (
          <>
            <div className="mb-4 flex flex-wrap items-center gap-3">
              <div className="flex flex-wrap rounded-xl border border-line bg-white p-1">
                <button
                  className={`rounded-lg px-3 py-2 text-sm ${view === "subjects" ? "bg-mint font-semibold text-forest" : "text-muted"}`}
                  onClick={() => setView("subjects")}
                >
                  My subjects ({subjectFiles.length})
                </button>
                <button
                  className={`rounded-lg px-3 py-2 text-sm ${view === "fields" ? "bg-mint font-semibold text-forest" : "text-muted"}`}
                  onClick={() => setView("fields")}
                >
                  My study fields ({fieldFiles.length})
                </button>
                <button
                  className={`rounded-lg px-3 py-2 text-sm ${view === "all" ? "bg-mint font-semibold text-forest" : "text-muted"}`}
                  onClick={() => setView("all")}
                >
                  All PDFs ({library.data?.length ?? 0})
                </button>
              </div>
              <input
                className="input min-w-48 flex-1"
                aria-label="Search PDF library"
                placeholder="Search titles or matched subjects..."
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
              <button
                className="button-primary"
                disabled={unmatchedSuggestionCount === 0 || linkMatched.isPending}
                onClick={() => linkMatched.mutate()}
              >
                {linkMatched.isPending
                  ? "Linking..."
                  : `Link all matched (${unmatchedSuggestionCount})`}
              </button>
            </div>
            {linkMatched.isSuccess && (
              <p className="mb-4 text-sm text-forest">
                Linked {linkMatched.data.linked_count} suggested subject matches.
              </p>
            )}
            {linkMatched.error && (
              <p role="alert" className="mb-4 error-message">
                {linkMatched.error.message}
              </p>
            )}

            {filteredFiles.length === 0 ? (
              <div className="empty-card">
                <p className="font-medium">
                  {view === "subjects"
                    ? "No PDFs match your subjects yet."
                    : view === "fields"
                      ? "No PDFs match your study fields yet."
                      : "No PDFs match your search."}
                </p>
                <p className="mt-1 text-sm text-muted">
                  {view === "subjects"
                    ? "Browse all PDFs or add a course name to a file name to match it."
                    : view === "fields"
                      ? "Browse all PDFs or try another view."
                      : "Try another search term."}
                </p>
              </div>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {filteredFiles.map((file) => {
                  const suggestedSubjectId =
                    file.matched_subject_ids.find(
                      (id) => !file.linked_subject_ids.includes(id),
                    ) ?? file.matched_subject_ids[0];
                  const selectedSubjectId =
                    selectedLibrarySubjectIds[file.id] ??
                    suggestedSubjectId?.toString() ??
                    "";
                  const managingLinks = managingLinksFor === file.id;
                  return (
                  <article className="panel flex min-w-0 flex-col" key={file.id}>
                    <h2 className="break-words font-semibold">{displayTitle(file.filename)}</h2>
                    <p className="mt-1 text-xs text-muted">
                      {formatBytes(file.size_bytes)}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {file.matched_subjects.length > 0 ? (
                        file.matched_subjects.map((subject) => (
                          <span className="library-tag" key={subject}>{subject}</span>
                        ))
                      ) : (
                        <span className="text-xs text-muted">No subject match</span>
                      )}
                    </div>
                    {file.linked_subject_ids.length > 0 && (
                      <div className="mt-2 flex items-center justify-between gap-2">
                        <p className="min-w-0 truncate text-xs text-forest">
                          Linked to {file.linked_subject_ids
                            .map((id) => subjectItems.find((subject) => subject.id === id)?.name)
                            .filter(Boolean)
                            .join(", ")}
                        </p>
                        <button
                          className="button-small shrink-0"
                          aria-expanded={managingLinks}
                          onClick={() =>
                            setManagingLinksFor(managingLinks ? undefined : file.id)
                          }
                        >
                          {managingLinks ? "Done" : "Edit links"}
                        </button>
                      </div>
                    )}
                    {(!file.linked_subject_ids.length || managingLinks) && (
                    <div className="mt-3 flex gap-2">
                      <select
                        className="input min-w-0 flex-1"
                        aria-label={`Choose a subject to link ${file.filename}`}
                        value={selectedSubjectId}
                        onChange={(event) =>
                          setSelectedLibrarySubjectIds((current) => ({
                            ...current,
                            [file.id]: event.target.value,
                          }))
                        }
                      >
                        <option value="">Link to subject...</option>
                        {subjectItems.map((subject) => (
                          <option key={subject.id} value={subject.id}>{subject.name}</option>
                        ))}
                      </select>
                      <button
                        className="button-secondary"
                        disabled={!selectedSubjectId || linkShared.isPending || file.linked_subject_ids.includes(Number(selectedSubjectId))}
                        onClick={() => linkShared.mutate({ pdfId: file.id, subjectId: Number(selectedSubjectId) })}
                      >
                        Link
                      </button>
                    </div>
                    )}
                    {managingLinks && file.linked_subject_ids.map((subjectId) => (
                      <div className="mt-2 flex items-center justify-between gap-2 text-sm" key={subjectId}>
                        <span>{subjectItems.find((subject) => subject.id === subjectId)?.name ?? "Subject"}</span>
                        <button
                          className="button-small text-rose-700"
                          disabled={unlinkShared.isPending}
                          onClick={() => unlinkShared.mutate({ pdfId: file.id, subjectId })}
                        >
                          Unlink
                        </button>
                      </div>
                    ))}
                    <button
                      className="button-primary mt-4 w-full"
                      onClick={() => void openPDF(file)}
                      disabled={openingPDF !== undefined}
                    >
                      {openingPDF === file.id ? "Opening..." : "Read PDF"}
                    </button>
                  </article>
                  );
                })}
              </div>
            )}
            {linkShared.error && (
              <p role="alert" className="mt-3 error-message">{linkShared.error.message}</p>
            )}
            {unlinkShared.error && (
              <p role="alert" className="mt-3 error-message">{unlinkShared.error.message}</p>
            )}
          </>
        )}
      </div>

      <section className="mx-auto mt-10 max-w-6xl">
        <header className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="eyebrow">PRIVATE TO YOUR ACCOUNT</p>
            <h2 className="mt-1 text-xl font-semibold">Your PDF inbox</h2>
            <p className="mt-1 text-sm text-muted">
              Upload from your phone or laptop. Files are private and can be
              assigned to a subject. You can also share a PDF from your phone
              when StudyVault is installed.
            </p>
          </div>
          <label className="button-primary cursor-pointer">
            {upload.isPending ? "Uploading..." : "Upload a PDF"}
            <input
              type="file"
              className="sr-only"
              accept="application/pdf,.pdf"
              onChange={onPersonalFileSelected}
              disabled={upload.isPending}
            />
          </label>
        </header>
        {upload.error && <p role="alert" className="mb-3 error-message">{upload.error.message}</p>}
        {assign.error && <p role="alert" className="mb-3 error-message">{assign.error.message}</p>}
        {remove.error && <p role="alert" className="mb-3 error-message">{remove.error.message}</p>}
        {inbox.isLoading ? (
          <p className="text-muted">Loading your PDF inbox...</p>
        ) : inbox.error ? (
          <p role="alert" className="error-message">{inbox.error.message}</p>
        ) : inbox.data?.length ? (
          <div className="space-y-2">
            {inbox.data.map((file) => {
              const selectedSubjectId =
                selectedInboxSubjectIds[file.id] ??
                file.suggested_subject_id?.toString() ??
                "";
              const confirmingSuggestion =
                file.suggested_subject_id === Number(selectedSubjectId);
              return (
              <article className="file-row flex-wrap" key={file.id}>
                <span className="min-w-0 flex-1 truncate font-medium">
                  {file.filename}
                  <span className="ml-2 text-xs font-normal text-muted">
                    {formatBytes(file.size_bytes)}
                  </span>
                  {file.suggested_subject_id && (
                    <span className="ml-2 text-xs text-forest">
                      Suggested: {subjectItems.find((item) => item.id === file.suggested_subject_id)?.name ?? "a subject"}
                    </span>
                  )}
                </span>
                <select
                  className="input max-w-56"
                  aria-label={`Choose a subject for ${file.filename}`}
                  value={selectedSubjectId}
                  onChange={(event) =>
                    setSelectedInboxSubjectIds((current) => ({
                      ...current,
                      [file.id]: event.target.value,
                    }))
                  }
                >
                  <option value="">Choose subject...</option>
                  {subjectItems.map((subject) => (
                    <option key={subject.id} value={subject.id}>{subject.name}</option>
                  ))}
                </select>
                <button
                  className="button-small text-forest"
                  onClick={() => void openPersonalPDF(file)}
                  disabled={openingPDF !== undefined}
                >
                  {openingPDF === `personal-${file.id}` ? "Opening..." : "Read"}
                </button>
                <button
                  className="button-small"
                  disabled={!selectedSubjectId || assign.isPending}
                  onClick={() => assign.mutate({ pdf: file.id, subjectId: Number(selectedSubjectId) })}
                >
                  {confirmingSuggestion ? "Confirm match" : "Assign"}
                </button>
                <button
                  className="button-small text-rose-700"
                  disabled={remove.isPending}
                  onClick={() => {
                    if (window.confirm(`Delete ${file.filename}?`)) remove.mutate(file.id);
                  }}
                >
                  Delete
                </button>
              </article>
              );
            })}
          </div>
        ) : (
          <div className="empty-card">Your inbox is clear. Upload a PDF to get started.</div>
        )}
      </section>
      {activePDF && (
        <PdfReaderDialog
          title={displayTitle(activePDF.title)}
          fileUrl={activePDF.url}
          availableSubjects={subjectItems}
          initialLinkedSubjectIds={activePDF.linkedSubjectIds}
          suggestedSubjectId={activePDF.suggestedSubjectId}
          initialPage={activePDF.initialPage}
          unlinkedMessage={activePDF.unlinkedMessage}
          onClose={() => setActivePDF(undefined)}
          onDownload={downloadPDF}
          onLinkSubject={async (subjectId) => {
            if (activePDF.resource.kind === "library") {
              await linkLibraryPDF(token!, subjectId, activePDF.resource.id);
            } else {
              await assignPersonalPDF(token!, activePDF.resource.id, subjectId);
            }
            await refreshPDFs();
            const linkedSubjectIds =
              activePDF.resource.kind === "library"
                ? Array.from(
                    new Set([...activePDF.linkedSubjectIds, subjectId]),
                  )
                : [subjectId];
            setActivePDF((current) =>
              current
                ? {
                    ...current,
                    source:
                      current.resource.kind === "library"
                        ? { library_pdf_id: current.resource.id }
                        : { personal_pdf_id: current.resource.id },
                    subjectId,
                    linkedSubjectIds,
                  }
                : current,
            );
            return linkedSubjectIds;
          }}
          onPageChange={(pageNumber) =>
            activePDF.resource.kind === "library"
              ? saveLibraryPDFProgress(
                  token!,
                  activePDF.resource.id,
                  pageNumber,
                ).then(() => undefined)
              : savePersonalPDFProgress(
                  token!,
                  activePDF.resource.id,
                  pageNumber,
                ).then(() => undefined)
          }
          onSaveNote={
            activePDF.source
              ? async (noteTitle, content, pageNumber, subjectId) => {
                  await createNote(token!, subjectId, {
                    title: noteTitle,
                    content,
                    page_number: pageNumber,
                    ...activePDF.source,
                  });
                  await queryClient.invalidateQueries({
                    queryKey: ["notes", String(subjectId)],
                  });
                }
              : undefined
          }
        />
      )}
    </ProtectedLayout>
  );
}

function displayTitle(filename: string) {
  return filename.replace(/\.pdf$/i, "").replace(/[_]+/g, " ");
}

function formatBytes(bytes: number) {
  return bytes < 1024 * 1024
    ? `${Math.ceil(bytes / 1024)} KB`
    : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
