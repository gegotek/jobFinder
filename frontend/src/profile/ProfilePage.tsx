import { useState, type ReactNode } from 'react'

import { ApiError } from '../api/client.ts'
import { useProfile, useUpdateProfile } from '../api/queries.ts'
import type { ProfileBody, Seniority, WeightsBody } from '../api/types.ts'
import { SENIORITY_OPTIONS } from '../offers/filters.ts'
import {
  toBody,
  toForm,
  weightsTotal,
  type ProfileErrors,
  type ProfileForm,
} from './profileForm.ts'

const LIST_FIELDS: { key: keyof Pick<
  ProfileForm,
  | 'required_skills'
  | 'nice_skills'
  | 'avoid_skills'
  | 'target_roles'
  | 'locations'
  | 'excluded_companies'
  | 'excluded_keywords'
>; label: string }[] = [
  { key: 'required_skills', label: 'Required skills' },
  { key: 'nice_skills', label: 'Nice skills' },
  { key: 'avoid_skills', label: 'Avoid skills' },
  { key: 'target_roles', label: 'Target roles' },
  { key: 'locations', label: 'Locations' },
  { key: 'excluded_companies', label: 'Excluded companies' },
  { key: 'excluded_keywords', label: 'Excluded keywords' },
]

const WEIGHT_FIELDS: { key: keyof WeightsBody; label: string }[] = [
  { key: 'technology', label: 'Technology' },
  { key: 'role_seniority', label: 'Role and seniority' },
  { key: 'salary', label: 'Salary' },
  { key: 'work_mode', label: 'Work mode' },
  { key: 'location', label: 'Location' },
]

const PROFILE_SENIORITY = SENIORITY_OPTIONS.filter((option) => option.value !== 'unknown')

export function ProfilePage() {
  const profile = useProfile()
  const [version, setVersion] = useState(0)
  const [savedMessage, setSavedMessage] = useState<string | null>(null)

  return (
    <section className="flex flex-col gap-4">
      <h2 className="text-2xl font-medium">Profile</h2>
      {profile.isPending ? <p>Loading profile…</p> : null}
      {profile.isError ? (
        <p>{profile.error instanceof ApiError ? profile.error.detail : 'API unavailable'}</p>
      ) : null}
      {profile.data ? (
        <ProfileEditor
          key={version}
          initial={profile.data}
          savedMessage={savedMessage}
          onSaveStart={() => setSavedMessage(null)}
          onSaved={(rescored) => {
            setSavedMessage(`Saved. ${rescored} offers re-scored.`)
            setVersion((current) => current + 1)
          }}
        />
      ) : null}
    </section>
  )
}

function ProfileEditor({
  initial,
  savedMessage,
  onSaveStart,
  onSaved,
}: {
  initial: ProfileBody
  savedMessage: string | null
  onSaveStart: () => void
  onSaved: (rescored: number) => void
}) {
  const [form, setForm] = useState(() => toForm(initial))
  const [errors, setErrors] = useState<ProfileErrors>({})
  const [saveError, setSaveError] = useState<string | null>(null)
  const update = useUpdateProfile()
  const total = weightsTotal(form)

  function updateForm(change: Partial<ProfileForm>) {
    setForm((current) => ({ ...current, ...change }))
  }

  async function save() {
    onSaveStart()
    const result = toBody(form)
    if (!result.ok) {
      setErrors(result.errors)
      setSaveError(null)
      return
    }
    setErrors({})
    setSaveError(null)
    try {
      const response = await update.mutateAsync(result.body)
      onSaved(response.rescored)
    } catch (error) {
      setSaveError(error instanceof ApiError ? error.detail : 'API unavailable')
    }
  }

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault()
        void save()
      }}
    >
      {LIST_FIELDS.map((field) => (
        <label key={field.key} className="flex flex-col gap-1">
          {field.label}
          <textarea
            value={form[field.key]}
            onChange={(event) => updateForm({ [field.key]: event.target.value })}
          />
        </label>
      ))}
      <fieldset className="flex flex-col gap-1">
        <legend>Seniority</legend>
        {PROFILE_SENIORITY.map((option) => (
          <label key={option.value} className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.seniority.includes(option.value)}
              onChange={() =>
                updateForm({ seniority: toggleSeniority(form.seniority, option.value) })
              }
            />
            {option.label}
          </label>
        ))}
      </fieldset>
      <Field
        label="Minimum salary"
        error={errors.min_salary_pln_month}
        errorId="min-salary-error"
      >
        <input
          inputMode="numeric"
          value={form.min_salary_pln_month}
          aria-invalid={errors.min_salary_pln_month !== undefined}
          aria-describedby={errors.min_salary_pln_month ? 'min-salary-error' : undefined}
          onChange={(event) => updateForm({ min_salary_pln_month: event.target.value })}
        />
      </Field>
      <label className="flex flex-col gap-1">
        Preferred contract
        <select
          value={form.preferred_contract}
          onChange={(event) =>
            updateForm({
              preferred_contract: event.target.value === 'employment' ? 'employment' : 'b2b',
            })
          }
        >
          <option value="b2b">B2B</option>
          <option value="employment">Employment</option>
        </select>
      </label>
      <label className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={form.remote_ok}
          onChange={(event) => updateForm({ remote_ok: event.target.checked })}
        />
        Remote OK
      </label>
      <fieldset className="flex flex-col gap-1">
        <legend>Weights</legend>
        {WEIGHT_FIELDS.map((field) => (
          <Field
            key={field.key}
            label={field.label}
            error={errors[field.key]}
            errorId={`${field.key}-error`}
          >
            <input
              inputMode="numeric"
              value={form.weights[field.key]}
              aria-invalid={errors[field.key] !== undefined}
              aria-describedby={errors[field.key] ? `${field.key}-error` : undefined}
              onChange={(event) =>
                updateForm({ weights: { ...form.weights, [field.key]: event.target.value } })
              }
            />
          </Field>
        ))}
        <p>{total === null ? 'Total — / 100' : `Total ${total} / 100`}</p>
        {errors.weights_total ? <p>{errors.weights_total}</p> : null}
      </fieldset>
      <button type="submit" disabled={update.isPending}>
        Save
      </button>
      {savedMessage ? <p>{savedMessage}</p> : null}
      {saveError ? <p>{saveError}</p> : null}
    </form>
  )
}

function Field({
  label,
  error,
  errorId,
  children,
}: {
  label: string
  error?: string
  errorId: string
  children: ReactNode
}) {
  return (
    <div className="flex flex-col gap-1">
      <label className="flex flex-col gap-1">
        {label}
        {children}
      </label>
      {error ? <p id={errorId}>{error}</p> : null}
    </div>
  )
}

function toggleSeniority(values: Seniority[], value: Seniority): Seniority[] {
  return values.includes(value) ? values.filter((item) => item !== value) : [...values, value]
}
