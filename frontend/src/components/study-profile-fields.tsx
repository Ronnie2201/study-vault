"use client";

import type { StudyLevel } from "@/lib/types";

export type StudyProfileFormValue = {
  fields_of_study: string[];
  study_level: StudyLevel | "";
  study_year: string;
  institution: string;
  interests: string;
};

export function StudyProfileFields({
  value,
  fields,
  onChange,
}: {
  value: StudyProfileFormValue;
  fields: string[];
  onChange: (value: StudyProfileFormValue) => void;
}) {
  function toggleField(field: string, checked: boolean) {
    const selected = checked
      ? [...value.fields_of_study, field]
      : value.fields_of_study.filter((item) => item !== field);
    if (selected.length <= 5) {
      onChange({ ...value, fields_of_study: selected });
    }
  }

  return (
    <div className="space-y-5">
      <fieldset>
        <legend className="field-label">Fields of study</legend>
        <p className="mb-3 text-xs text-muted">
          Choose up to five. We use these to tailor course suggestions.
        </p>
        <div className="grid gap-2 sm:grid-cols-2">
          {fields.map((field) => {
            const checked = value.fields_of_study.includes(field);
            return (
              <label
                key={field}
                className="flex cursor-pointer items-center gap-2 rounded-xl border border-line bg-white px-3 py-2 text-sm"
              >
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={!checked && value.fields_of_study.length >= 5}
                  onChange={(event) => toggleField(field, event.target.checked)}
                />
                {field}
              </label>
            );
          })}
        </div>
      </fieldset>

      <div className="grid gap-4 sm:grid-cols-2">
        <label className="field-label">
          Study level
          <select
            className="input"
            value={value.study_level}
            onChange={(event) => {
              const selectedLevel = event.target.value;
              onChange({
                ...value,
                study_level:
                  selectedLevel === "undergraduate" ||
                  selectedLevel === "graduate"
                    ? selectedLevel
                    : "",
              });
            }}
          >
            <option value="">Choose later (optional)</option>
            <option value="undergraduate">Undergraduate</option>
            <option value="graduate">Graduate</option>
          </select>
        </label>
        <label className="field-label">
          Current year (optional)
          <input
            className="input"
            type="number"
            min={1}
            max={8}
            value={value.study_year}
            onChange={(event) =>
              onChange({ ...value, study_year: event.target.value })
            }
            placeholder="1-8"
          />
        </label>
      </div>

      <label className="field-label">
        School or institution (optional)
        <input
          className="input"
          maxLength={150}
          value={value.institution}
          onChange={(event) =>
            onChange({ ...value, institution: event.target.value })
          }
          placeholder="Your university or college"
        />
      </label>

      <label className="field-label">
        Topics you enjoy (optional)
        <input
          className="input"
          maxLength={500}
          value={value.interests}
          onChange={(event) =>
            onChange({ ...value, interests: event.target.value })
          }
          placeholder="e.g. robotics, AI, renewable energy"
        />
        <span className="mt-1 block text-xs font-normal text-muted">
          Separate topics with commas. We use them to improve recommendation
          ranking.
        </span>
      </label>
    </div>
  );
}
