export type User = {
  id: number;
  email: string;
  full_name: string;
  fields_of_study: string[];
  study_level: StudyLevel | null;
  study_year: number | null;
  institution: string | null;
  interests: string[];
  created_at: string;
};

export type StudyLevel = "undergraduate" | "graduate";

export type StudyProfileUpdate = {
  full_name?: string;
  fields_of_study?: string[];
  study_level?: StudyLevel | null;
  study_year?: number | null;
  institution?: string | null;
  interests?: string[];
};

export type TokenResponse = {
  access_token: string;
  token_type: string;
  user: User;
};

export type CourseRecommendation = {
  slug: string;
  title: string;
  description: string;
  fields: string[];
  tags: string[];
  study_level: StudyLevel;
  suggested_year: number;
  matched_fields: string[];
  matched_interests: string[];
  already_added: boolean;
};

export type Subject = {
  id: number;
  user_id: number;
  name: string;
  code: string | null;
  color: string;
  created_at: string;
};

export type Note = {
  id: number;
  subject_id: number;
  library_pdf_id: string | null;
  personal_pdf_id: number | null;
  page_number: number | null;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
};

export type DeadlineType = "exam" | "assignment" | "project" | "other";

export type Deadline = {
  id: number;
  subject_id: number;
  title: string;
  due_date: string;
  type: DeadlineType;
  is_completed: boolean;
  created_at: string;
};

export type Attachment = {
  id: number;
  subject_id: number;
  filename: string;
  content_type: string;
  size_bytes: number;
  created_at: string;
};

export type LibraryPDF = {
  id: string;
  filename: string;
  size_bytes: number;
  matched_subjects: string[];
  matched_subject_ids: number[];
  matched_fields: string[];
  linked_subject_ids: number[];
};

export type SubjectLibraryPDF = {
  id: string;
  filename: string;
  size_bytes: number;
  linked: boolean;
  suggested: boolean;
};

export type PersonalPDF = {
  id: number;
  filename: string;
  size_bytes: number;
  subject_id: number | null;
  suggested_subject_id: number | null;
  classification_confidence: number | null;
  classification_reason: string;
  created_at: string;
};

export type PDFReadingProgress = {
  page_number: number;
};

export type AttachmentPreviewSection = {
  heading: string;
  content: string;
};

export type AttachmentTextPreview = {
  filename: string;
  sections: AttachmentPreviewSection[];
};

export type Page<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};

export type DashboardSummary = {
  subject_count: number;
  note_count: number;
  upcoming_deadline_count: number;
  upcoming_deadlines: (Deadline & { subject_name: string })[];
};

export type NoteSearchResult = Omit<
  Note,
  "library_pdf_id" | "personal_pdf_id" | "page_number"
> & { subject_name: string };
