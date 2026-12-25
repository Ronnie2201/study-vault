import type {
  Attachment,
  CourseRecommendation,
  DashboardSummary,
  Deadline,
  DeadlineType,
  LibraryPDF,
  Note,
  NoteSearchResult,
  Page,
  PDFReadingProgress,
  PersonalPDF,
  Subject,
  SubjectLibraryPDF,
  StudyProfileUpdate,
  TokenResponse,
  User,
} from "@/lib/types";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
const AUTH_STORAGE_KEY = "studyvault_token";
const AUTH_CHANGE_EVENT = "studyvault-auth-change";

let refreshPromise: Promise<string | null> | null = null;

function getErrorMessage(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return null;

  const issues: unknown[] = detail;
  const messages = issues.flatMap((issue) => {
    if (typeof issue === "string") return [issue];
    if (!issue || typeof issue !== "object" || !("msg" in issue)) return [];

    const message = typeof issue.msg === "string" ? issue.msg : null;
    if (!message) return [];

    const location =
      "loc" in issue && Array.isArray(issue.loc)
        ? issue.loc
            .filter(
              (part): part is string | number =>
                typeof part === "string" || typeof part === "number",
            )
            .slice(1)
            .join(".")
        : "";
    return [location ? `${location}: ${message}` : message];
  });

  return messages.length ? messages.join("; ") : null;
}

function storeAccessToken(token: string | null) {
  if (token) {
    window.localStorage.setItem(AUTH_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(AUTH_STORAGE_KEY);
  }
  window.dispatchEvent(new Event(AUTH_CHANGE_EVENT));
}

async function responseError(response: Response): Promise<Error> {
  const body = (await response.json().catch(() => null)) as
    | { detail?: unknown }
    | null;
  return new Error(
    getErrorMessage(body?.detail) ?? `Request failed (${response.status})`,
  );
}

async function refreshAccessToken(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_URL}/auth/refresh`, {
      method: "POST",
      credentials: "include",
    })
      .then(async (response) => {
        if (response.status === 401) {
          storeAccessToken(null);
          return null;
        }
        if (!response.ok) throw await responseError(response);

        const result = (await response.json()) as TokenResponse;
        storeAccessToken(result.access_token);
        return result.access_token;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

async function sendRequest(
  path: string,
  token: string | undefined,
  options: RequestInit,
): Promise<Response> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof options.body === "string") {
    headers.set("Content-Type", "application/json");
  }

  return fetch(`${API_URL}${path}`, {
    ...options,
    credentials: options.credentials ?? "include",
    headers,
  });
}

export async function request<T>(
  path: string,
  token?: string,
  options: RequestInit = {},
): Promise<T> {
  let response = await sendRequest(path, token, options);
  if (
    response.status === 401 &&
    token &&
    path !== "/auth/refresh" &&
    path !== "/auth/logout"
  ) {
    const refreshedToken = await refreshAccessToken();
    if (refreshedToken) {
      response = await sendRequest(path, refreshedToken, options);
    }
  }
  if (!response.ok) {
    throw await responseError(response);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export async function login(email: string, password: string) {
  const body = new URLSearchParams({ username: email, password });
  return request<TokenResponse>("/auth/login", undefined, {
    method: "POST",
    body,
  });
}

export const requestPasswordReset = (email: string) =>
  request<{ message: string }>("/auth/password-reset/request", undefined, {
    method: "POST",
    body: JSON.stringify({ email }),
  });

export const confirmPasswordReset = (token: string, newPassword: string) =>
  request<{ message: string }>("/auth/password-reset/confirm", undefined, {
    method: "POST",
    body: JSON.stringify({ token, new_password: newPassword }),
  });

export async function logout() {
  return request<void>("/auth/logout", undefined, { method: "POST" });
}

export async function register(
  full_name: string,
  email: string,
  password: string,
  profile: Omit<StudyProfileUpdate, "full_name">,
) {
  return request<TokenResponse>("/auth/register", undefined, {
    method: "POST",
    body: JSON.stringify({ full_name, email, password, ...profile }),
  });
}

export const getSubjects = (token: string) =>
  request<Page<Subject>>("/subjects/?page_size=100", token);

export const getDashboard = (token: string) =>
  request<DashboardSummary>("/dashboard/summary", token);

export const getProfile = (token: string) => request<User>("/auth/me", token);

export const updateProfile = (token: string, data: StudyProfileUpdate) =>
  request<User>("/auth/me", token, {
    method: "PATCH",
    body: JSON.stringify(data),
  });

export const getStudyFields = () => request<string[]>("/recommendations/fields");

export const getCourseRecommendations = (token: string) =>
  request<CourseRecommendation[]>("/recommendations/courses", token);

export const getLibraryPDFs = (token: string) =>
  request<LibraryPDF[]>("/library/pdfs", token);

export async function getLibraryPDF(token: string, id: string): Promise<Blob> {
  return requestBlob(`/library/pdfs/${encodeURIComponent(id)}`, token);
}

export const getLibraryPDFProgress = (token: string, id: string) =>
  request<PDFReadingProgress>(
    `/library/pdfs/${encodeURIComponent(id)}/progress`,
    token,
  );

export const saveLibraryPDFProgress = (
  token: string,
  id: string,
  pageNumber: number,
) =>
  request<PDFReadingProgress>(
    `/library/pdfs/${encodeURIComponent(id)}/progress`,
    token,
    { method: "PUT", body: JSON.stringify({ page_number: pageNumber }) },
  );

export async function getPersonalPDF(token: string, id: number): Promise<Blob> {
  return requestBlob(`/personal-pdfs/${id}/content`, token);
}

export const getPersonalPDFProgress = (token: string, id: number) =>
  request<PDFReadingProgress>(`/personal-pdfs/${id}/progress`, token);

export const savePersonalPDFProgress = (
  token: string,
  id: number,
  pageNumber: number,
) =>
  request<PDFReadingProgress>(
    `/personal-pdfs/${id}/progress`,
    token,
    { method: "PUT", body: JSON.stringify({ page_number: pageNumber }) },
  );

async function requestBlob(path: string, token: string): Promise<Blob> {
  let response = await sendRequest(path, token, {});
  if (response.status === 401) {
    const refreshedToken = await refreshAccessToken();
    if (refreshedToken) response = await sendRequest(path, refreshedToken, {});
  }
  if (!response.ok) throw await responseError(response);
  return response.blob();
}

export const getSubjectLibraryPDFs = (token: string, subjectId: number) =>
  request<SubjectLibraryPDF[]>(
    `/library/subjects/${subjectId}/pdfs`,
    token,
  );

export const linkLibraryPDF = (
  token: string,
  subjectId: number,
  pdfId: string,
) =>
  request<void>(
    `/library/subjects/${subjectId}/pdfs/${encodeURIComponent(pdfId)}`,
    token,
    { method: "POST" },
  );

export const unlinkLibraryPDF = (
  token: string,
  subjectId: number,
  pdfId: string,
) =>
  request<void>(
    `/library/subjects/${subjectId}/pdfs/${encodeURIComponent(pdfId)}`,
    token,
    { method: "DELETE" },
  );

export const linkAllMatchedLibraryPDFs = (token: string) =>
  request<{ linked_count: number }>("/library/link-matched", token, {
    method: "POST",
  });

export const getPersonalPDFInbox = (token: string) =>
  request<PersonalPDF[]>("/personal-pdfs/inbox", token);

export const getSubjectPersonalPDFs = (token: string, subjectId: number) =>
  request<PersonalPDF[]>(`/subjects/${subjectId}/personal-pdfs`, token);

export function uploadPersonalPDF(token: string, file: File) {
  const body = new FormData();
  body.set("file", file);
  return request<PersonalPDF>("/personal-pdfs/inbox", token, {
    method: "POST",
    body,
  });
}

export const assignPersonalPDF = (
  token: string,
  pdfId: number,
  subjectId: number,
) =>
  request<PersonalPDF>(
    `/personal-pdfs/${pdfId}/assign/${subjectId}`,
    token,
    { method: "POST" },
  );

export const deletePersonalPDF = (token: string, pdfId: number) =>
  request<void>(`/personal-pdfs/${pdfId}`, token, { method: "DELETE" });

export const addRecommendedCourse = (token: string, slug: string) =>
  request<Subject>(
    `/recommendations/courses/${encodeURIComponent(slug)}/add`,
    token,
    { method: "POST" },
  );

export const getSubject = (token: string, id: string) =>
  request<Subject>(`/subjects/${id}`, token);

export const getNotes = (token: string, id: string) =>
  request<Page<Note>>(`/subjects/${id}/notes?page_size=100`, token);

export const getDeadlines = (token: string, id: string) =>
  request<Page<Deadline>>(`/subjects/${id}/deadlines?page_size=100`, token);

export const getAttachments = (token: string, id: string) =>
  request<Attachment[]>(`/subjects/${id}/attachments`, token);

export const searchNotes = (token: string, q: string) =>
  request<Page<NoteSearchResult>>(
    `/search/notes?q=${encodeURIComponent(q)}&page_size=20`,
    token,
  );

export const createSubject = (
  token: string,
  data: { name: string; code: string; color: string },
) =>
  request<Subject>("/subjects/", token, {
    method: "POST",
    body: JSON.stringify(data),
  });

export const updateSubject = (
  token: string,
  id: number,
  data: Partial<Pick<Subject, "name" | "code" | "color">>,
) =>
  request<Subject>(`/subjects/${id}`, token, {
    method: "PATCH",
    body: JSON.stringify(data),
  });

export const deleteSubject = (token: string, id: number) =>
  request<void>(`/subjects/${id}`, token, { method: "DELETE" });

export const createNote = (
  token: string,
  subjectId: number,
  data: {
    title: string;
    content: string;
    library_pdf_id?: string;
    personal_pdf_id?: number;
    page_number?: number;
  },
) =>
  request<Note>(`/subjects/${subjectId}/notes`, token, {
    method: "POST",
    body: JSON.stringify(data),
  });

export const updateNote = (
  token: string,
  id: number,
  data: { title: string; content: string },
) =>
  request<Note>(`/notes/${id}`, token, {
    method: "PATCH",
    body: JSON.stringify(data),
  });

export const deleteNote = (token: string, id: number) =>
  request<void>(`/notes/${id}`, token, { method: "DELETE" });

export const createDeadline = (
  token: string,
  subjectId: number,
  data: { title: string; due_date: string; type: DeadlineType },
) =>
  request<Deadline>(`/subjects/${subjectId}/deadlines`, token, {
    method: "POST",
    body: JSON.stringify(data),
  });

export const updateDeadline = (
  token: string,
  id: number,
  data: Partial<Pick<Deadline, "is_completed" | "title" | "due_date" | "type">>,
) =>
  request<Deadline>(`/deadlines/${id}`, token, {
    method: "PATCH",
    body: JSON.stringify(data),
  });

export const deleteDeadline = (token: string, id: number) =>
  request<void>(`/deadlines/${id}`, token, { method: "DELETE" });

export const uploadAttachment = (
  token: string,
  subjectId: number,
  file: File,
) => {
  const body = new FormData();
  body.set("file", file);
  return request<Attachment>(`/subjects/${subjectId}/attachments`, token, {
    method: "POST",
    body,
  });
};

export const deleteAttachment = (token: string, id: number) =>
  request<void>(`/attachments/${id}`, token, { method: "DELETE" });

export const attachmentUrl = (id: number) =>
  `${API_URL}/attachments/${id}/download`;

export const attachmentPreviewUrl = (id: number) =>
  `${API_URL}/attachments/${id}/preview`;
