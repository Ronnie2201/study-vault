"use client";

import dynamic from "next/dynamic";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";

const PdfCanvas = dynamic(
  () => import("@/components/pdf-canvas").then((module) => module.PdfCanvas),
  {
    ssr: false,
    loading: () => (
      <p className="p-4 text-sm text-muted">Preparing the PDF reader...</p>
    ),
  },
);

export function PdfReaderDialog({
  title,
  fileUrl,
  onClose,
  onDownload,
  onSaveNote,
  availableSubjects = [],
  initialLinkedSubjectIds = [],
  suggestedSubjectId,
  initialPage = 1,
  allowUnlinkedNotes = false,
  onLinkSubject,
  onPageChange,
  unlinkedMessage = "Assign or link this PDF to a subject before saving notes alongside it.",
}: {
  title: string;
  fileUrl: string;
  onClose: () => void;
  onDownload: () => void;
  onSaveNote?: (
    title: string,
    content: string,
    pageNumber: number,
    subjectId: number,
  ) => Promise<void>;
  availableSubjects?: { id: number; name: string }[];
  initialLinkedSubjectIds?: number[];
  suggestedSubjectId?: number;
  initialPage?: number;
  allowUnlinkedNotes?: boolean;
  onLinkSubject?: (subjectId: number) => Promise<number[]>;
  onPageChange?: (pageNumber: number) => Promise<void>;
  unlinkedMessage?: string;
}) {
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [error, setError] = useState("");
  const [progressError, setProgressError] = useState("");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [linking, setLinking] = useState(false);
  const [closing, setClosing] = useState(false);
  const [currentPage, setCurrentPage] = useState(initialPage);
  const [selectedSubjectId, setSelectedSubjectId] = useState(
    String(
      suggestedSubjectId ??
        initialLinkedSubjectIds[0] ??
        (availableSubjects.length === 1 ? availableSubjects[0].id : ""),
    ),
  );
  const [linkedSubjectIds, setLinkedSubjectIds] = useState(
    initialLinkedSubjectIds,
  );
  const onPageChangeRef = useRef(onPageChange);
  const progressTimerRef = useRef<number | undefined>(undefined);

  const close = useCallback(async () => {
    if (progressTimerRef.current !== undefined) {
      window.clearTimeout(progressTimerRef.current);
    }
    setClosing(true);
    try {
      await onPageChangeRef.current?.(currentPage);
      onClose();
    } catch (cause) {
      setProgressError(
        cause instanceof Error
          ? cause.message
          : "Unable to save reading progress.",
      );
      setClosing(false);
    }
  }, [currentPage, onClose]);

  useEffect(() => {
    onPageChangeRef.current = onPageChange;
  }, [onPageChange]);

  useEffect(() => {
    progressTimerRef.current = window.setTimeout(() => {
      if (onPageChangeRef.current) {
        void onPageChangeRef.current(currentPage).catch((cause: unknown) => {
          setProgressError(
            cause instanceof Error
              ? cause.message
              : "Unable to save reading progress.",
          );
        });
      }
    }, 500);
    return () => {
      if (progressTimerRef.current !== undefined) {
        window.clearTimeout(progressTimerRef.current);
      }
    };
  }, [currentPage]);

  useEffect(() => {
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") void close();
    };
    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [close]);

  async function saveNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!onSaveNote) return;
    const subjectId = Number(selectedSubjectId);
    if (
      !Number.isInteger(subjectId) ||
      subjectId < 1 ||
      (!allowUnlinkedNotes && !linkedSubjectIds.includes(subjectId))
    ) {
      setError(unlinkedMessage);
      return;
    }
    setError("");
    setSaving(true);
    try {
      await onSaveNote(noteTitle, noteContent, currentPage, subjectId);
      setNoteTitle("");
      setNoteContent("");
      setSaved(true);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save note.");
    } finally {
      setSaving(false);
    }
  }

  async function linkSelectedSubject() {
    const subjectId = Number(selectedSubjectId);
    if (!onLinkSubject || !Number.isInteger(subjectId) || subjectId < 1) return;
    setError("");
    setLinking(true);
    try {
      const nextLinkedSubjectIds = await onLinkSubject(subjectId);
      setLinkedSubjectIds(nextLinkedSubjectIds);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to link this PDF.");
    } finally {
      setLinking(false);
    }
  }

  const selectedId = Number(selectedSubjectId);
  const isSelectedSubjectLinked = linkedSubjectIds.includes(selectedId);
  const canSaveNote =
    Boolean(onSaveNote) &&
    (allowUnlinkedNotes || isSelectedSubjectLinked);

  return (
    <div className="preview-backdrop">
      <section
        className="pdf-reader-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="pdf-reader-title"
      >
        <header className="preview-header">
          <h2 id="pdf-reader-title" className="truncate font-semibold">
            {title}
          </h2>
          <div className="flex shrink-0 gap-2">
            <button className="button-secondary" onClick={onDownload}>
              Download
            </button>
            <button
              className="button-secondary"
              onClick={() => void close()}
              disabled={closing}
            >
              {closing ? "Saving..." : "Close"}
            </button>
          </div>
        </header>
        <div className="pdf-reader-layout">
          <PdfCanvas
            key={fileUrl}
            fileUrl={fileUrl}
            initialPage={initialPage}
            onPageChange={setCurrentPage}
          />
          <aside className="pdf-notes-panel">
            <p className="eyebrow">STUDY ALONGSIDE</p>
            <h3 className="mb-3 mt-1 font-semibold">Notes for this PDF</h3>
            {availableSubjects.length > 0 && (
              <div className="mb-4 space-y-2">
                <label className="block text-sm font-medium" htmlFor="pdf-subject">
                  Subject
                </label>
                <div className="flex gap-2">
                  <select
                    id="pdf-subject"
                    className="input min-w-0 flex-1"
                    value={selectedSubjectId}
                    onChange={(event) => {
                      setSelectedSubjectId(event.target.value);
                      setSaved(false);
                    }}
                  >
                    <option value="">Choose a subject...</option>
                    {availableSubjects.map((subject) => (
                      <option key={subject.id} value={subject.id}>
                        {subject.name}
                      </option>
                    ))}
                  </select>
                  {onLinkSubject && (
                    <button
                      type="button"
                      className="button-secondary"
                      disabled={
                        !selectedSubjectId || isSelectedSubjectLinked || linking
                      }
                      onClick={() => void linkSelectedSubject()}
                    >
                      {linking
                        ? "Linking..."
                        : isSelectedSubjectLinked
                          ? "Linked"
                          : "Link"}
                    </button>
                  )}
                </div>
              </div>
            )}
            {canSaveNote ? (
              <form className="space-y-3" onSubmit={saveNote}>
                <input
                  className="input"
                  placeholder="Note title"
                  required
                  maxLength={200}
                  value={noteTitle}
                  onChange={(event) => {
                    setNoteTitle(event.target.value);
                    setSaved(false);
                  }}
                />
                <textarea
                  className="input min-h-40 resize-y"
                  aria-label="PDF note content in Markdown"
                  placeholder="Write notes while you read. Markdown is supported."
                  maxLength={100000}
                  value={noteContent}
                  onChange={(event) => {
                    setNoteContent(event.target.value);
                    setSaved(false);
                  }}
                />
                <p className="text-xs text-muted">
                  Saved with a link to page {currentPage}.
                </p>
                {error && <p role="alert" className="error-message">{error}</p>}
                {saved && <p className="text-sm text-forest">Note saved.</p>}
                <button className="button-primary w-full" disabled={saving}>
                  {saving ? "Saving..." : "Save note"}
                </button>
              </form>
            ) : (
              <p className="text-sm leading-6 text-muted">
                {availableSubjects.length
                  ? unlinkedMessage
                  : "Add a subject before saving notes alongside a PDF."}
              </p>
            )}
            {progressError && (
              <p role="alert" className="mt-3 error-message">{progressError}</p>
            )}
          </aside>
        </div>
      </section>
    </div>
  );
}
