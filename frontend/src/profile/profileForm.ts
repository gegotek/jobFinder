import type { ProfileBody, Seniority, WeightsBody } from '../api/types.ts'

export type ProfileForm = {
  required_skills: string
  nice_skills: string
  avoid_skills: string
  target_roles: string
  locations: string
  excluded_companies: string
  excluded_keywords: string
  seniority: Seniority[]
  min_salary_pln_month: string
  preferred_contract: 'b2b' | 'employment'
  remote_ok: boolean
  weights: Record<keyof WeightsBody, string>
}

export type ProfileErrors = Partial<
  Record<'min_salary_pln_month' | keyof WeightsBody | 'weights_total', string>
>

const WEIGHT_KEYS: (keyof WeightsBody)[] = [
  'technology',
  'role_seniority',
  'salary',
  'work_mode',
  'location',
]

const WHOLE_NUMBER = /^\d+$/
const NUMBER_ERROR = 'Enter a whole number of 0 or more'

export function toForm(profile: ProfileBody): ProfileForm {
  return {
    required_skills: profile.required_skills.join('\n'),
    nice_skills: profile.nice_skills.join('\n'),
    avoid_skills: profile.avoid_skills.join('\n'),
    target_roles: profile.target_roles.join('\n'),
    locations: profile.locations.join('\n'),
    excluded_companies: profile.excluded_companies.join('\n'),
    excluded_keywords: profile.excluded_keywords.join('\n'),
    seniority: [...profile.seniority],
    min_salary_pln_month:
      profile.min_salary_pln_month === null ? '' : String(profile.min_salary_pln_month),
    preferred_contract: profile.preferred_contract,
    remote_ok: profile.remote_ok,
    weights: {
      technology: String(profile.weights.technology),
      role_seniority: String(profile.weights.role_seniority),
      salary: String(profile.weights.salary),
      work_mode: String(profile.weights.work_mode),
      location: String(profile.weights.location),
    },
  }
}

export function toBody(
  form: ProfileForm,
): { ok: true; body: ProfileBody } | { ok: false; errors: ProfileErrors } {
  const errors: ProfileErrors = {}
  const salary = parseSalary(form.min_salary_pln_month)
  if (!salary.ok) {
    errors.min_salary_pln_month = NUMBER_ERROR
  }

  const weights = {} as WeightsBody
  for (const key of WEIGHT_KEYS) {
    const parsed = parseWeight(form.weights[key])
    if (parsed === null) {
      errors[key] = NUMBER_ERROR
    } else {
      weights[key] = parsed
    }
  }

  const total = weightsTotal(form)
  if (total !== null && total !== 100) {
    errors.weights_total = `Weights must sum to 100 (now ${total})`
  }

  if (Object.keys(errors).length > 0 || !salary.ok) {
    return { ok: false, errors }
  }

  return {
    ok: true,
    body: {
      required_skills: parseLines(form.required_skills),
      nice_skills: parseLines(form.nice_skills),
      avoid_skills: parseLines(form.avoid_skills),
      target_roles: parseLines(form.target_roles),
      seniority: [...form.seniority],
      min_salary_pln_month: salary.value,
      preferred_contract: form.preferred_contract,
      remote_ok: form.remote_ok,
      locations: parseLines(form.locations),
      excluded_companies: parseLines(form.excluded_companies),
      excluded_keywords: parseLines(form.excluded_keywords),
      weights,
    },
  }
}

export function weightsTotal(form: ProfileForm): number | null {
  let total = 0
  for (const key of WEIGHT_KEYS) {
    const parsed = parseWeight(form.weights[key])
    if (parsed === null) {
      return null
    }
    total += parsed
  }
  return total
}

function parseLines(value: string): string[] {
  return value
    .split('\n')
    .map((line) => line.trim())
    .filter((line) => line !== '')
}

function parseSalary(value: string): { ok: true; value: number | null } | { ok: false } {
  const trimmed = value.trim()
  if (trimmed === '') {
    return { ok: true, value: null }
  }
  if (!WHOLE_NUMBER.test(trimmed)) {
    return { ok: false }
  }
  const parsed = Number(trimmed)
  if (!Number.isSafeInteger(parsed)) {
    return { ok: false }
  }
  return { ok: true, value: parsed }
}

function parseWeight(value: string): number | null {
  const trimmed = value.trim()
  if (trimmed === '' || !WHOLE_NUMBER.test(trimmed)) {
    return null
  }
  const parsed = Number(trimmed)
  return Number.isSafeInteger(parsed) ? parsed : null
}
