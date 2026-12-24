"use client";

import Link from "next/link";
import Image from "next/image";
import { ChangeEvent, FormEvent, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ProtectedLayout } from "@/components/protected-layout";
import { PdfReaderDialog } from "@/components/pdf-reader-dialog";
import {
  assignPersonalPDF,
  getLibraryPDF,
  getLibraryPDFProgress,
  attachmentPreviewUrl,
  attachmentUrl,
  createDeadline,
  createNote,
  deletePersonalPDF,
  deleteAttachment,
  deleteDeadline,
  deleteNote,
  deleteSubject,
  getAttachments,
  getDeadlines,
  getNotes,
  getPersonalPDF,
  getPersonalPDFProgress,
  getSubjectLibraryPDFs,
  getSubjectPersonalPDFs,
  getSubject,
  linkLibraryPDF,
  saveLibraryPDFProgress,
  savePersonalPDFProgress,
  updateDeadline,
  updateNote,
  updateSubject,
  unlinkLibraryPDF,
  uploadPersonalPDF,
  uploadAttachment,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type {
  Attachment,
  AttachmentPreviewSection,
  AttachmentTextPreview,
  Deadline,
  DeadlineType,
  Note,
  PersonalPDF,
  SubjectLibraryPDF,
} from "@/lib/types";

type ActivePreview =
  | {
      kind: "media";
      file: Attachment;
      contentType: string;
      objectUrl: string;
    }
  | {
      kind: "text";
      file: Attachment;
      sections: AttachmentPreviewSection[];
    };

type ActivePDF = {
  title: string;
  url: string;
  resource?: { kind: "library"; id: string } | { kind: "personal"; id: number };
  source?: { library_pdf_id?: string; personal_pdf_id?: number };
  linkedSubjectIds?: number[];
  suggestedSubjectId?: number;
  initialPage?: number;
  subjectId?: number;
  allowUnlinkedNotes?: boolean;
  unlinkedMessage?: string;
};

export default function SubjectPage() {
  const params = useParams<{ subjectId: string }>();
  const subjectId = params.subjectId;
  const { token } = useAuth();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [deadlineTitle, setDeadlineTitle] = useState("");
  const [deadlineDate, setDeadlineDate] = useState("");
  const [deadlineType, setDeadlineType] = useState<DeadlineType>("assignment");
  const [subjectName, setSubjectName] = useState("");
  const [subjectCode, setSubjectCode] = useState("");
  const [error, setError] = useState("");
  const [activePreview, setActivePreview] = useState<ActivePreview | null>(null);
  const [activePDF, setActivePDF] = useState<ActivePDF | null>(null);
  const [previewingAttachmentId, setPreviewingAttachmentId] = useState<
    number | null
  >(null);

  const subject = useQuery({
    queryKey: ["subject", subjectId],
    queryFn: () => getSubject(token!, subjectId),
    enabled: Boolean(token && subjectId),
  });
  const notes = useQuery({
    queryKey: ["notes", subjectId],
    queryFn: () => getNotes(token!, subjectId),
    enabled: Boolean(token && subjectId),
  });
  const deadlines = useQuery({
    queryKey: ["deadlines", subjectId],
    queryFn: () => getDeadlines(token!, subjectId),
    enabled: Boolean(token && subjectId),
  });
  const attachments = useQuery({
    queryKey: ["attachments", subjectId],
    queryFn: () => getAttachments(token!, subjectId),
    enabled: Boolean(token && subjectId),
  });
  const coursePDFs = useQuery({
    queryKey: ["subject-library-pdfs", subjectId],
    queryFn: () => getSubjectLibraryPDFs(token!, Number(subjectId)),
    enabled: Boolean(token && subjectId),
  });
  const personalPDFs = useQuery({
    queryKey: ["subject-personal-pdfs", subjectId],
    queryFn: () => getSubjectPersonalPDFs(token!, Number(subjectId)),
    enabled: Boolean(token && subjectId),
  });

  const activePDFUrl = activePDF?.url;
  const activePreviewUrl =
    activePreview?.kind === "media" ? activePreview.objectUrl : undefined;
  useEffect(
    () => () => {
      if (activePDFUrl) URL.revokeObjectURL(activePDFUrl);
    },
    [activePDFUrl],
  );
  useEffect(
    () => () => {
      if (activePreviewUrl) URL.revokeObjectURL(activePreviewUrl);
    },
    [activePreviewUrl],
  );

  async function refreshSubjectData() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["subject", subjectId] }),
      queryClient.invalidateQueries({ queryKey: ["notes", subjectId] }),
      queryClient.invalidateQueries({ queryKey: ["deadlines", subjectId] }),
      queryClient.invalidateQueries({ queryKey: ["attachments", subjectId] }),
      queryClient.invalidateQueries({ queryKey: ["subject-library-pdfs", subjectId] }),
      queryClient.invalidateQueries({ queryKey: ["subject-personal-pdfs", subjectId] }),
      queryClient.invalidateQueries({ queryKey: ["personal-pdf-inbox"] }),
      queryClient.invalidateQueries({ queryKey: ["library-pdfs"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);
  }

  const addNote = useMutation({
    mutationFn: () => createNote(token!, Number(subjectId), { title, content }),
    onSuccess: async () => {
      setTitle("");
      setContent("");
      await refreshSubjectData();
    },
  });
  const addDeadline = useMutation({
    mutationFn: () =>
      createDeadline(token!, Number(subjectId), {
        title: deadlineTitle,
        due_date: new Date(deadlineDate).toISOString(),
        type: deadlineType,
      }),
    onSuccess: async () => {
      setDeadlineTitle("");
      setDeadlineDate("");
      await refreshSubjectData();
    },
  });
  const removeSubject = useMutation({
    mutationFn: () => deleteSubject(token!, Number(subjectId)),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["subjects"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      router.replace("/dashboard");
    },
  });
  const saveSubject = useMutation({
    mutationFn: () =>
      updateSubject(token!, Number(subjectId), {
        name: subjectName.trim() || subject.data?.name || "",
        code: subjectCode || subject.data?.code || "",
      }),
    onSuccess: refreshSubjectData,
  });
  const upload = useMutation({
    mutationFn: (file: File) =>
      uploadAttachment(token!, Number(subjectId), file),
    onSuccess: refreshSubjectData,
  });
  const removeAttachment = useMutation({
    mutationFn: (id: number) => deleteAttachment(token!, id),
    onSuccess: refreshSubjectData,
  });
  const linkCoursePDF = useMutation({
    mutationFn: (pdfId: string) =>
      linkLibraryPDF(token!, Number(subjectId), pdfId),
    onSuccess: refreshSubjectData,
  });
  const unlinkCoursePDF = useMutation({
    mutationFn: (pdfId: string) =>
      unlinkLibraryPDF(token!, Number(subjectId), pdfId),
    onSuccess: refreshSubjectData,
  });
  const uploadPersonal = useMutation({
    mutationFn: async (file: File) => {
      const pdf = await uploadPersonalPDF(token!, file);
      if (pdf.subject_id !== Number(subjectId)) {
        return assignPersonalPDF(token!, pdf.id, Number(subjectId));
      }
      return pdf;
    },
    onSuccess: refreshSubjectData,
  });
  const removePersonalPDF = useMutation({
    mutationFn: (id: number) => deletePersonalPDF(token!, id),
    onSuccess: refreshSubjectData,
  });

  function submitNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    addNote.mutate();
  }
  function submitDeadline(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    addDeadline.mutate();
  }
  function onFileSelected(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) upload.mutate(file);
    event.target.value = "";
  }
  function onPersonalPDFSelected(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) uploadPersonal.mutate(file);
    event.target.value = "";
  }

  async function openCoursePDF(file: SubjectLibraryPDF) {
    setError("");
    try {
      const [blob, progress] = await Promise.all([
        getLibraryPDF(token!, file.id),
        getLibraryPDFProgress(token!, file.id),
      ]);
      setActivePDF({
        title: file.filename,
        url: URL.createObjectURL(blob),
        resource: { kind: "library", id: file.id },
        source: file.linked ? { library_pdf_id: file.id } : undefined,
        linkedSubjectIds: file.linked ? [Number(subjectId)] : [],
        suggestedSubjectId: file.suggested ? Number(subjectId) : undefined,
        initialPage: progress.page_number,
        subjectId: Number(subjectId),
        unlinkedMessage:
          "Link this shared PDF to the subject before saving notes alongside it.",
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to open this PDF.");
    }
  }

  async function openPersonalCoursePDF(file: PersonalPDF) {
    setError("");
    try {
      const [blob, progress] = await Promise.all([
        getPersonalPDF(token!, file.id),
        getPersonalPDFProgress(token!, file.id),
      ]);
      setActivePDF({
        title: file.filename,
        url: URL.createObjectURL(blob),
        resource: { kind: "personal", id: file.id },
        source: { personal_pdf_id: file.id },
        linkedSubjectIds: [Number(subjectId)],
        initialPage: progress.page_number,
        subjectId: Number(subjectId),
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to open this PDF.");
    }
  }

  async function openNotePage(note: Note) {
    if (!note.page_number) return;
    setError("");
    try {
      if (note.library_pdf_id) {
        const blob = await getLibraryPDF(token!, note.library_pdf_id);
        setActivePDF({
          title:
            coursePDFs.data?.find((file) => file.id === note.library_pdf_id)
              ?.filename ?? "Course PDF",
          url: URL.createObjectURL(blob),
          resource: { kind: "library", id: note.library_pdf_id },
          source: { library_pdf_id: note.library_pdf_id },
          linkedSubjectIds: [Number(subjectId)],
          initialPage: note.page_number,
          subjectId: Number(subjectId),
        });
        return;
      }
      if (note.personal_pdf_id) {
        const blob = await getPersonalPDF(token!, note.personal_pdf_id);
        setActivePDF({
          title:
            personalPDFs.data?.find((file) => file.id === note.personal_pdf_id)
              ?.filename ?? "Personal PDF",
          url: URL.createObjectURL(blob),
          resource: { kind: "personal", id: note.personal_pdf_id },
          source: { personal_pdf_id: note.personal_pdf_id },
          linkedSubjectIds: [Number(subjectId)],
          initialPage: note.page_number,
          subjectId: Number(subjectId),
        });
        return;
      }
      setError("This note is no longer linked to a PDF.");
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Unable to open the PDF page.",
      );
    }
  }

  function downloadActivePDF() {
    if (!activePDF) return;
    const link = document.createElement("a");
    link.href = activePDF.url;
    link.download = activePDF.title;
    link.click();
  }

  async function downloadFile(file: Attachment) {
    setError("");
    try {
      const response = await fetch(attachmentUrl(file.id), {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error(`Download failed (${response.status})`);
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = file.filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to download file.");
    }
  }

  async function previewFile(file: Attachment) {
    setError("");
    setPreviewingAttachmentId(file.id);
    try {
      const response = await fetch(attachmentPreviewUrl(file.id), {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as
          | { detail?: string }
          | null;
        throw new Error(body?.detail ?? `Preview failed (${response.status})`);
      }

      if (response.headers.get("content-type")?.includes("application/json")) {
        const result = (await response.json()) as AttachmentTextPreview;
        replacePreview({ kind: "text", file, sections: result.sections });
      } else {
        const blob = await response.blob();
        const objectUrl = URL.createObjectURL(blob);
        if (blob.type === "application/pdf") {
          setActivePDF({
            title: file.filename,
            url: objectUrl,
            allowUnlinkedNotes: true,
          });
        } else {
          replacePreview({
            kind: "media",
            file,
            contentType: blob.type,
            objectUrl,
          });
        }
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to preview file.");
    } finally {
      setPreviewingAttachmentId(null);
    }
  }

  const activePDFResource = activePDF?.resource;

  function replacePreview(nextPreview: ActivePreview) {
    setActivePreview(nextPreview);
  }

  function closePreview() {
    setActivePreview(null);
  }

  return (
    <ProtectedLayout>
      <div className="mx-auto max-w-5xl">
        <Link href="/dashboard" className="text-sm font-medium text-forest hover:underline">← Back to overview</Link>
        {subject.isLoading ? <p className="mt-8 text-muted">Loading subject...</p> : subject.error ? <p className="mt-8 error-message">{subject.error.message}</p> : !subject.data ? <p className="mt-8 text-muted">Subject not found.</p> : (
          <>
            <header className="mb-8 mt-6 flex flex-wrap items-start justify-between gap-4">
              <div className="flex gap-4">
                <span className="mt-2 h-12 w-2 rounded-full" style={{ backgroundColor: subject.data.color }} />
                <div>
                  <p className="eyebrow">{subject.data.code || "SUBJECT"}</p>
                  <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">{subject.data.name}</h1>
                  <p className="mt-2 text-muted">Keep your class notes and next steps together.</p>
                </div>
              </div>
              <button
                className="button-secondary text-rose-700"
                onClick={() => {
                  if (window.confirm("Delete this subject and all of its notes and deadlines?")) {
                    removeSubject.mutate();
                  }
                }}
                disabled={removeSubject.isPending}
              >
                {removeSubject.isPending ? "Deleting..." : "Delete subject"}
              </button>
            </header>
            {error && <p role="alert" className="mb-4 error-message">{error}</p>}
            {removeSubject.error && <p role="alert" className="mb-4 error-message">{removeSubject.error.message}</p>}
            <form
              className="panel mb-8 grid gap-3 sm:grid-cols-[1fr_1fr_auto]"
              onSubmit={(event) => {
                event.preventDefault();
                saveSubject.mutate();
              }}
            >
              <input className="input" aria-label="Subject name" placeholder={subject.data.name} value={subjectName} onChange={(event) => setSubjectName(event.target.value)} />
              <input className="input" aria-label="Course code" placeholder={subject.data.code || "Course code"} value={subjectCode} onChange={(event) => setSubjectCode(event.target.value)} />
              <button className="button-secondary" disabled={saveSubject.isPending}>{saveSubject.isPending ? "Saving..." : "Edit subject"}</button>
            </form>
            {saveSubject.error && <p className="mb-4 error-message">{saveSubject.error.message}</p>}

            <div className="grid gap-8 lg:grid-cols-[1.2fr_0.8fr]">
              <section>
                <div className="mb-4 flex items-end justify-between"><div><p className="eyebrow">YOUR KNOWLEDGE</p><h2 className="mt-1 text-xl font-semibold">Study notes</h2></div><span className="text-sm text-muted">{notes.data?.total ?? 0} notes</span></div>
                {notes.isLoading ? <p className="text-muted">Loading notes...</p> : notes.error ? <p className="error-message">{notes.error.message}</p> : (notes.data?.items.length ?? 0) === 0 ? <div className="empty-card">Your first note is waiting to be written.</div> : (
                  <div className="space-y-3">{notes.data?.items.map((note) => <NoteCard key={note.id} note={note} token={token!} onChange={refreshSubjectData} onOpenPage={(item) => void openNotePage(item)} />)}</div>
                )}
                <form onSubmit={submitNote} className="panel mt-4 space-y-3">
                  <h3 className="font-semibold">Add a note</h3>
                  <input className="input" placeholder="Note title" required maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} />
                  <textarea className="input min-h-32 resize-y" aria-label="Note content in Markdown" placeholder="Write down the important ideas... Markdown is supported." maxLength={100000} value={content} onChange={(event) => setContent(event.target.value)} />
                  {addNote.error && <p className="error-message">{addNote.error.message}</p>}
                  <button className="button-primary" disabled={addNote.isPending}>{addNote.isPending ? "Saving..." : "Save note"}</button>
                </form>
              </section>

              <div className="space-y-8">
                <section>
                  <p className="eyebrow">PLAN AHEAD</p><h2 className="mb-4 mt-1 text-xl font-semibold">Deadlines</h2>
                  {deadlines.isLoading ? <p className="text-muted">Loading deadlines...</p> : deadlines.error ? <p className="error-message">{deadlines.error.message}</p> : (deadlines.data?.items.length ?? 0) === 0 ? <div className="empty-card">No deadlines for this subject yet.</div> : (
                    <div className="space-y-2">{deadlines.data?.items.map((deadline) => <DeadlineRow key={deadline.id} deadline={deadline} token={token!} onChange={refreshSubjectData} />)}</div>
                  )}
                  <form onSubmit={submitDeadline} className="panel mt-3 space-y-3">
                    <h3 className="font-semibold">Add a deadline</h3>
                    <input className="input" placeholder="What is due?" required maxLength={200} value={deadlineTitle} onChange={(event) => setDeadlineTitle(event.target.value)} />
                    <input className="input" type="datetime-local" required value={deadlineDate} onChange={(event) => setDeadlineDate(event.target.value)} />
                    <select className="input" value={deadlineType} onChange={(event) => setDeadlineType(event.target.value as DeadlineType)}>
                      <option value="assignment">Assignment</option><option value="exam">Exam</option><option value="project">Project</option><option value="other">Other</option>
                    </select>
                    {addDeadline.error && <p className="error-message">{addDeadline.error.message}</p>}
                    <button className="button-primary w-full" disabled={addDeadline.isPending}>{addDeadline.isPending ? "Adding..." : "Add deadline"}</button>
                  </form>
                </section>

                <section>
                  <p className="eyebrow">SHARED COURSE LIBRARY</p>
                  <h2 className="mb-3 mt-1 text-xl font-semibold">Course PDFs</h2>
                  {coursePDFs.isLoading ? (
                    <p className="text-sm text-muted">Finding course PDFs...</p>
                  ) : coursePDFs.error ? (
                    <p role="alert" className="error-message">{coursePDFs.error.message}</p>
                  ) : coursePDFs.data?.length ? (
                    <div className="space-y-2">
                      {coursePDFs.data.map((file) => (
                        <div className="file-row flex-wrap" key={file.id}>
                          <span className="min-w-0 flex-1 truncate font-medium">
                            {file.filename}
                            {file.suggested && (
                              <span className="ml-2 text-xs font-normal text-forest">Suggested</span>
                            )}
                          </span>
                          <button
                            className="button-small text-forest"
                            onClick={() => void openCoursePDF(file)}
                          >
                            Read
                          </button>
                          {file.linked ? (
                            <button
                              className="button-small"
                              disabled={unlinkCoursePDF.isPending}
                              onClick={() => unlinkCoursePDF.mutate(file.id)}
                            >
                              Unlink
                            </button>
                          ) : (
                            <button
                              className="button-small"
                              disabled={linkCoursePDF.isPending}
                              onClick={() => linkCoursePDF.mutate(file.id)}
                            >
                              Link to subject
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="empty-card text-sm">
                      No shared PDFs match this subject yet. Add a matching PDF
                      to the shared library or upload one below.
                    </div>
                  )}
                  {(linkCoursePDF.error || unlinkCoursePDF.error) && (
                    <p role="alert" className="mt-2 error-message">
                      {linkCoursePDF.error?.message ?? unlinkCoursePDF.error?.message}
                    </p>
                  )}
                </section>

                <section>
                  <p className="eyebrow">YOUR PRIVATE MATERIALS</p>
                  <h2 className="mb-3 mt-1 text-xl font-semibold">Personal PDFs</h2>
                  <label className="upload-card">
                    <span className="font-medium">
                      {uploadPersonal.isPending ? "Uploading..." : "Upload a private PDF"}
                    </span>
                    <span className="mt-1 block text-xs text-muted">
                      Private to your account · max 20 MB
                    </span>
                    <input
                      type="file"
                      className="sr-only"
                      accept="application/pdf,.pdf"
                      onChange={onPersonalPDFSelected}
                      disabled={uploadPersonal.isPending}
                    />
                  </label>
                  {uploadPersonal.error && (
                    <p role="alert" className="mt-2 error-message">{uploadPersonal.error.message}</p>
                  )}
                  {personalPDFs.isLoading ? (
                    <p className="mt-3 text-sm text-muted">Loading personal PDFs...</p>
                  ) : personalPDFs.error ? (
                    <p role="alert" className="mt-3 error-message">{personalPDFs.error.message}</p>
                  ) : personalPDFs.data?.length ? (
                    <div className="mt-3 space-y-2">
                      {personalPDFs.data.map((file) => (
                        <div className="file-row flex-wrap" key={file.id}>
                          <span className="min-w-0 flex-1 truncate font-medium">{file.filename}</span>
                          <button
                            className="button-small text-forest"
                            onClick={() => void openPersonalCoursePDF(file)}
                          >
                            Read &amp; take notes
                          </button>
                          <button
                            className="button-small text-rose-700"
                            disabled={removePersonalPDF.isPending}
                            onClick={() => {
                              if (window.confirm(`Delete ${file.filename}?`)) {
                                removePersonalPDF.mutate(file.id);
                              }
                            }}
                          >
                            Delete
                          </button>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="mt-3 text-sm text-muted">No private PDFs in this subject yet.</p>
                  )}
                  {removePersonalPDF.error && (
                    <p role="alert" className="mt-2 error-message">{removePersonalPDF.error.message}</p>
                  )}
                </section>

                <section>
                  <p className="eyebrow">COURSE MATERIALS</p><h2 className="mb-4 mt-1 text-xl font-semibold">Other files</h2>
                  <label className="upload-card">
                    <span className="font-medium">{upload.isPending ? "Uploading..." : "Add a file"}</span>
                    <span className="mt-1 block text-xs text-muted">PDF, Office documents, or images · max 20 MB</span>
                    <input type="file" className="sr-only" accept=".pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp" onChange={onFileSelected} disabled={upload.isPending} />
                  </label>
                  {upload.error && <p className="mt-2 error-message">{upload.error.message}</p>}
                  {error && <p role="alert" className="mt-2 error-message">{error}</p>}
                  {attachments.isLoading ? <p className="mt-3 text-sm text-muted">Loading files...</p> : attachments.error ? <p className="mt-3 error-message">{attachments.error.message}</p> : (attachments.data?.length ?? 0) > 0 && (
                    <div className="mt-3 space-y-2">{attachments.data?.map((file) => (
                      <div key={file.id} className="file-row">
                        <span className="min-w-0 flex-1 truncate font-medium">{file.filename}<span className="ml-2 text-xs font-normal text-muted">{formatBytes(file.size_bytes)}</span></span>
                        <button className="button-small text-forest" disabled={previewingAttachmentId !== null} onClick={() => previewFile(file)}>{previewingAttachmentId === file.id ? "Loading..." : "Read"}</button>
                        <button className="button-small" onClick={() => downloadFile(file)}>Download</button>
                        <button className="button-small text-rose-700" aria-label={`Delete ${file.filename}`} disabled={removeAttachment.isPending} onClick={() => { if (window.confirm(`Delete ${file.filename}?`)) removeAttachment.mutate(file.id); }}>Delete</button>
                      </div>
                    ))}</div>
                  )}
                  {removeAttachment.error && <p className="mt-2 error-message">{removeAttachment.error.message}</p>}
                </section>
              </div>
            </div>
          </>
        )}
      </div>
      {activePreview && (
        <AttachmentPreviewDialog
          preview={activePreview}
          onClose={closePreview}
          onDownload={() => downloadFile(activePreview.file)}
        />
      )}
      {activePDF && (
        <PdfReaderDialog
          title={activePDF.title}
          fileUrl={activePDF.url}
          availableSubjects={
            subject.data
              ? [{ id: subject.data.id, name: subject.data.name }]
              : []
          }
          initialLinkedSubjectIds={activePDF.linkedSubjectIds}
          suggestedSubjectId={activePDF.suggestedSubjectId}
          initialPage={activePDF.initialPage}
          allowUnlinkedNotes={activePDF.allowUnlinkedNotes}
          unlinkedMessage={activePDF.unlinkedMessage}
          onClose={() => setActivePDF(null)}
          onDownload={downloadActivePDF}
          onLinkSubject={
            activePDFResource
              ? async (selectedSubjectId) => {
                  if (activePDFResource.kind === "library") {
                    await linkLibraryPDF(
                      token!,
                      selectedSubjectId,
                      activePDFResource.id,
                    );
                  } else {
                    await assignPersonalPDF(
                      token!,
                      activePDFResource.id,
                      selectedSubjectId,
                    );
                  }
                  await refreshSubjectData();
                  const linkedSubjectIds =
                    activePDFResource.kind === "library"
                      ? Array.from(
                          new Set([
                            ...(activePDF.linkedSubjectIds ?? []),
                            selectedSubjectId,
                          ]),
                        )
                      : [selectedSubjectId];
                  setActivePDF((current) =>
                    current
                      ? {
                          ...current,
                          source:
                            current.resource?.kind === "library"
                              ? { library_pdf_id: current.resource.id }
                              : current.resource?.kind === "personal"
                                ? { personal_pdf_id: current.resource.id }
                                : undefined,
                          subjectId: selectedSubjectId,
                          linkedSubjectIds,
                        }
                      : current,
                  );
                  return linkedSubjectIds;
                }
              : undefined
          }
          onPageChange={
            activePDFResource?.kind === "library"
              ? (pageNumber) =>
                  saveLibraryPDFProgress(
                    token!,
                    activePDFResource.id,
                    pageNumber,
                  ).then(() => undefined)
              : activePDFResource?.kind === "personal"
                ? (pageNumber) =>
                    savePersonalPDFProgress(
                      token!,
                      activePDFResource.id,
                      pageNumber,
                    ).then(() => undefined)
                : undefined
          }
          onSaveNote={
            activePDF.source || activePDF.allowUnlinkedNotes
              ? async (noteTitle, noteContent, pageNumber, selectedSubjectId) => {
                  await createNote(token!, selectedSubjectId, {
                    title: noteTitle,
                    content: noteContent,
                    page_number: pageNumber,
                    ...(activePDF.source ?? {}),
                  });
                  await refreshSubjectData();
                }
              : undefined
          }
        />
      )}
    </ProtectedLayout>
  );
}

function AttachmentPreviewDialog({
  preview,
  onClose,
  onDownload,
}: {
  preview: ActivePreview;
  onClose: () => void;
  onDownload: () => void;
}) {
  useEffect(() => {
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [onClose]);

  return (
    <div className="preview-backdrop">
      <section
        className="preview-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="attachment-preview-title"
      >
        <header className="preview-header">
          <h2 id="attachment-preview-title" className="truncate font-semibold">
            {preview.file.filename}
          </h2>
          <div className="flex shrink-0 gap-2">
            <button className="button-secondary" onClick={onDownload}>
              Download original
            </button>
            <button
              className="button-secondary"
              onClick={onClose}
              aria-label="Close preview"
            >
              Close
            </button>
          </div>
        </header>
        {preview.kind === "media" ? (
          preview.contentType === "application/pdf" ? (
            <iframe
              className="preview-pdf"
              src={preview.objectUrl}
              title={`Preview of ${preview.file.filename}`}
              referrerPolicy="no-referrer"
            />
          ) : (
            <div className="preview-image-wrap">
              <Image
                className="preview-image"
                src={preview.objectUrl}
                alt={preview.file.filename}
                fill
                sizes="100vw"
                unoptimized
              />
            </div>
          )
        ) : (
          <div className="preview-text">
            <p className="mb-5 rounded-xl bg-paper p-3 text-sm text-muted">
              Text extracted from the Office file. Original slide/document
              formatting is not shown in this preview.
            </p>
            {preview.sections.map((section, index) => (
              <article key={`${section.heading}-${index}`} className="preview-section">
                <h3 className="font-semibold">{section.heading}</h3>
                <p className="mt-2 whitespace-pre-wrap text-sm leading-7 text-muted">
                  {section.content}
                </p>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function NoteCard({
  note,
  token,
  onChange,
  onOpenPage,
}: {
  note: Note;
  token: string;
  onChange: () => Promise<void>;
  onOpenPage: (note: Note) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [title, setTitle] = useState(note.title);
  const [content, setContent] = useState(note.content);
  const queryClient = useQueryClient();
  const save = useMutation({
    mutationFn: () => updateNote(token, note.id, { title, content }),
    onSuccess: async () => {
      setEditing(false);
      setExpanded(false);
      await onChange();
    },
  });
  const remove = useMutation({
    mutationFn: () => deleteNote(token, note.id),
    onSuccess: async () => {
      await onChange();
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  return (
    <article className="note-card">
      {editing ? (
        <form onSubmit={(event) => { event.preventDefault(); save.mutate(); }} className="space-y-3">
          <input className="input" required maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} />
          <textarea className="input min-h-32 resize-y" aria-label="Note content in Markdown" maxLength={100000} value={content} onChange={(event) => setContent(event.target.value)} />
          {save.error && <p className="error-message">{save.error.message}</p>}
          <div className="flex gap-2"><button className="button-primary" disabled={save.isPending}>Save</button><button type="button" className="button-secondary" onClick={() => setEditing(false)}>Cancel</button></div>
        </form>
      ) : (
        <>
          <div className="flex items-start justify-between gap-3"><h3 className="font-semibold">{note.title}</h3><span className="shrink-0 text-xs text-muted">{new Date(note.updated_at).toLocaleDateString()}</span></div>
          {expanded ? (
            <div className="markdown-content mt-3 text-sm leading-6 text-muted">
              {note.content ? <ReactMarkdown remarkPlugins={[remarkGfm]}>{note.content}</ReactMarkdown> : "No note content yet."}
            </div>
          ) : (
            <p className="mt-3 line-clamp-3 whitespace-pre-line text-sm leading-6 text-muted">
              {note.content || "No note content yet."}
            </p>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            {note.page_number &&
              (note.library_pdf_id || note.personal_pdf_id) && (
                <button
                  type="button"
                  className="button-small text-forest"
                  onClick={() => onOpenPage(note)}
                >
                  p. {note.page_number}
                </button>
              )}
            <button
              type="button"
              className="button-small text-forest"
              aria-expanded={expanded}
              onClick={() => setExpanded((value) => !value)}
            >
              {expanded ? "Collapse" : "Read note"}
            </button>
            <button className="button-small" onClick={() => setEditing(true)}>Edit</button>
            <button className="button-small text-rose-700" disabled={remove.isPending} onClick={() => { if (window.confirm("Delete this note?")) remove.mutate(); }}>Delete</button>
          </div>
          {remove.error && <p className="mt-2 error-message">{remove.error.message}</p>}
        </>
      )}
    </article>
  );
}

function DeadlineRow({ deadline, token, onChange }: { deadline: Deadline; token: string; onChange: () => Promise<void> }) {
  const queryClient = useQueryClient();
  const complete = useMutation({
    mutationFn: () => updateDeadline(token, deadline.id, { is_completed: !deadline.is_completed }),
    onSuccess: onChange,
  });
  const remove = useMutation({
    mutationFn: () => deleteDeadline(token, deadline.id),
    onSuccess: async () => {
      await onChange();
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
  return (
    <div className={`deadline-row ${deadline.is_completed ? "opacity-60" : ""}`}>
      <label className="flex min-w-0 flex-1 cursor-pointer items-start gap-3">
        <input type="checkbox" checked={deadline.is_completed} onChange={() => complete.mutate()} className="mt-1 accent-forest" />
        <span className="min-w-0"><span className={`block truncate font-medium ${deadline.is_completed ? "line-through" : ""}`}>{deadline.title}</span><span className="mt-1 block text-xs text-muted">{new Date(deadline.due_date).toLocaleString()} · {deadline.type}</span></span>
      </label>
      <button className="text-sm text-muted hover:text-rose-700" aria-label={`Delete ${deadline.title}`} onClick={() => { if (window.confirm("Delete this deadline?")) remove.mutate(); }}>×</button>
      {(complete.error || remove.error) && <p className="basis-full text-xs text-rose-700">{complete.error?.message ?? remove.error?.message}</p>}
    </div>
  );
}

function formatBytes(bytes: number) {
  return bytes < 1024 * 1024 ? `${Math.ceil(bytes / 1024)} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
