"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ProtectedLayout } from "@/components/protected-layout";
import { StudyProfileFields } from "@/components/study-profile-fields";
import type { StudyProfileFormValue } from "@/components/study-profile-fields";
import {
  addRecommendedCourse,
  getCourseRecommendations,
  getProfile,
  getStudyFields,
  updateProfile,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

const EMPTY_STUDY_PROFILE: StudyProfileFormValue = {
  fields_of_study: [],
  study_level: "",
  study_year: "",
  institution: "",
  interests: "",
};

export default function ProfilePage() {
  const { token } = useAuth();
  const queryClient = useQueryClient();
  const [fullName, setFullName] = useState<string | null>(null);
  const [studyProfile, setStudyProfile] =
    useState<StudyProfileFormValue | null>(null);
  const [saved, setSaved] = useState(false);

  const profile = useQuery({
    queryKey: ["profile"],
    queryFn: () => getProfile(token!),
    enabled: Boolean(token),
  });
  const studyFields = useQuery({
    queryKey: ["study-fields"],
    queryFn: getStudyFields,
  });
  const recommendations = useQuery({
    queryKey: ["recommendations"],
    queryFn: () => getCourseRecommendations(token!),
    enabled: Boolean(token),
  });

  const currentStudyProfile = studyProfile ?? (
    profile.data
      ? {
          fields_of_study: profile.data.fields_of_study,
          study_level: profile.data.study_level ?? "",
          study_year: profile.data.study_year?.toString() ?? "",
          institution: profile.data.institution ?? "",
          interests: profile.data.interests.join(", "),
        }
      : EMPTY_STUDY_PROFILE
  );
  const currentFullName = fullName ?? profile.data?.full_name ?? "";

  const saveProfile = useMutation({
    mutationFn: () =>
      updateProfile(token!, {
        full_name: currentFullName.trim(),
        fields_of_study: currentStudyProfile.fields_of_study,
        study_level: currentStudyProfile.study_level || null,
        study_year: currentStudyProfile.study_year
          ? Number(currentStudyProfile.study_year)
          : null,
        institution: currentStudyProfile.institution.trim() || null,
        interests: currentStudyProfile.interests
          .split(",")
          .map((interest) => interest.trim())
          .filter(Boolean),
      }),
    onSuccess: async () => {
      setSaved(true);
      setFullName(null);
      setStudyProfile(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["profile"] }),
        queryClient.invalidateQueries({ queryKey: ["recommendations"] }),
      ]);
    },
  });
  const addCourse = useMutation({
    mutationFn: (slug: string) => addRecommendedCourse(token!, slug),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["subjects"] }),
        queryClient.invalidateQueries({ queryKey: ["recommendations"] }),
      ]);
    },
  });

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaved(false);
    saveProfile.mutate();
  }

  return (
    <ProtectedLayout>
      <div className="mx-auto max-w-5xl space-y-10">
        <header>
          <p className="eyebrow">YOUR ACCOUNT</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">
            Your learning profile
          </h1>
          <p className="mt-2 max-w-2xl text-muted">
            Tell StudyVault what you study and what interests you. We use this
            to rank relevant courses; your personal subjects remain yours.
          </p>
        </header>

        <section className="panel">
          <h2 className="text-xl font-semibold">Profile and study preferences</h2>
          {profile.isLoading || studyFields.isLoading ? (
            <p className="mt-4 text-muted">Loading your profile...</p>
          ) : profile.error ? (
            <p role="alert" className="mt-4 error-message">
              {profile.error.message}
            </p>
          ) : studyFields.error ? (
            <p role="alert" className="mt-4 error-message">
              {studyFields.error.message}
            </p>
          ) : (
            <form onSubmit={save} className="mt-6 space-y-5">
              <label className="field-label">
                Full name
                <input
                  className="input"
                  minLength={2}
                  maxLength={100}
                  required
                  value={currentFullName}
                  onChange={(event) => {
                    setSaved(false);
                    setFullName(event.target.value);
                  }}
                />
              </label>
              <label className="field-label">
                Email
                <input className="input" value={profile.data?.email ?? ""} readOnly />
                <span className="mt-1 block text-xs font-normal text-muted">
                  Email changes are not available yet.
                </span>
              </label>
              <StudyProfileFields
                value={currentStudyProfile}
                fields={studyFields.data ?? []}
                onChange={(value) => {
                  setSaved(false);
                  setStudyProfile(value);
                }}
              />
              {saveProfile.error && (
                <p role="alert" className="error-message">
                  {saveProfile.error.message}
                </p>
              )}
              {saved && (
                <p role="status" className="text-sm font-medium text-forest">
                  Profile saved.
                </p>
              )}
              <button
                className="button-primary"
                disabled={
                  saveProfile.isPending ||
                  !currentStudyProfile.fields_of_study.length
                }
              >
                {saveProfile.isPending ? "Saving..." : "Save profile"}
              </button>
            </form>
          )}
        </section>

        <section>
          <div className="mb-4">
            <p className="eyebrow">PERSONALIZED FOR YOU</p>
            <h2 className="mt-1 text-xl font-semibold">Suggested courses</h2>
            <p className="mt-1 text-sm text-muted">
              Suggestions are based on your selected fields, study level, year,
              and interests. Add any course to your subjects when it is useful.
            </p>
          </div>
          {recommendations.isLoading ? (
            <p className="text-muted">Finding courses for your profile...</p>
          ) : recommendations.error ? (
            <p role="alert" className="error-message">
              {recommendations.error.message}
            </p>
          ) : !currentStudyProfile.fields_of_study.length ? (
            <div className="empty-card">
              <p className="font-medium">Choose a field of study to begin.</p>
              <p className="mt-1 text-sm text-muted">
                Save your profile preferences to see relevant courses here.
              </p>
            </div>
          ) : !recommendations.data?.length ? (
            <div className="empty-card">
              <p className="font-medium">No matches in the course catalog yet.</p>
              <p className="mt-1 text-sm text-muted">
                Your existing subjects are unaffected. Try adding another field
                of study or interest.
              </p>
            </div>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {recommendations.data.map((course) => (
                <article key={course.slug} className="panel flex flex-col">
                  <div className="flex-1">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <h3 className="font-semibold">{course.title}</h3>
                      <span className="rounded-full bg-mint px-2.5 py-1 text-xs font-medium text-forest">
                        {course.study_level} · year {course.suggested_year}
                      </span>
                    </div>
                    <p className="mt-2 text-sm leading-6 text-muted">
                      {course.description}
                    </p>
                    <p className="mt-3 text-xs font-medium text-forest">
                      Matched: {course.matched_fields.join(", ")}
                    </p>
                    {course.matched_interests.length > 0 && (
                      <p className="mt-1 text-xs text-muted">
                        Interests: {course.matched_interests.join(", ")}
                      </p>
                    )}
                  </div>
                  <button
                    className="button-secondary mt-5 self-start"
                    disabled={course.already_added || addCourse.isPending}
                    onClick={() => addCourse.mutate(course.slug)}
                  >
                    {course.already_added
                      ? "In my subjects"
                      : addCourse.isPending &&
                          addCourse.variables === course.slug
                        ? "Adding..."
                        : "Add to my subjects"}
                  </button>
                </article>
              ))}
            </div>
          )}
          {addCourse.error && (
            <p role="alert" className="mt-3 error-message">
              {addCourse.error.message}
            </p>
          )}
        </section>
      </div>
    </ProtectedLayout>
  );
}
