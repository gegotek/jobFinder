import { useState } from 'react'

import type { OfferSort } from '../api/types.ts'
import {
  parseMinScoreDraft,
  parseSalaryMinDraft,
  SENIORITY_OPTIONS,
  SORT_OPTIONS,
  STATUS_OPTIONS,
  WORK_MODE_OPTIONS,
  type OfferFilters as OfferFilterValues,
  type ParsedNumber,
} from './filters.ts'

type OfferFiltersProps = {
  filters: OfferFilterValues
  hidden?: ('status' | 'include_inactive')[]
  draftKey: number
  onChange: (change: Partial<OfferFilterValues>) => void
  onClear: () => void
}

export function OfferFilters({
  filters,
  hidden = [],
  draftKey,
  onChange,
  onClear,
}: OfferFiltersProps) {
  const activeMoreFilters = [
    ...filters.seniority.map((value) => `seniority:${value}`),
    ...filters.work_mode.map((value) => `work_mode:${value}`),
    ...(hidden.includes('status') ? [] : filters.status.map((value) => `status:${value}`)),
  ]
  const activeKey = activeMoreFilters.join(',')
  const [previousActiveKey, setPreviousActiveKey] = useState(activeKey)
  const [moreFiltersOpen, setMoreFiltersOpen] = useState(activeMoreFilters.length > 0)

  if (activeKey !== previousActiveKey) {
    setPreviousActiveKey(activeKey)
    const previous = previousActiveKey.split(',')
    if (activeMoreFilters.some((filter) => !previous.includes(filter))) {
      setMoreFiltersOpen(true)
    }
  }

  return (
    <form
      className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4"
      onSubmit={(event) => {
        event.preventDefault()
      }}
    >
      <TextFilter
        key={`search-${draftKey}`}
        label="Search"
        value={filters.q}
        onApply={(q) => onChange({ q })}
      />
      <TextFilter
        key={`skills-${draftKey}`}
        label="Skills"
        value={filters.skills}
        onApply={(skills) => onChange({ skills })}
      />
      <TextFilter
        key={`source-${draftKey}`}
        label="Source"
        value={filters.source}
        onApply={(source) => onChange({ source })}
      />
      <TextFilter
        key={`location-${draftKey}`}
        label="Location"
        value={filters.location}
        onApply={(location) => onChange({ location })}
      />
      <NumberFilter
        key={`salary-${draftKey}`}
        label="Minimum salary"
        value={filters.salary_min}
        min={0}
        parseDraft={parseSalaryMinDraft}
        invalidMessage="Enter a whole number of 0 or more"
        onApply={(salary_min) => onChange({ salary_min })}
      />
      <NumberFilter
        key={`score-${draftKey}`}
        label="Minimum score"
        value={filters.min_score}
        min={0}
        max={100}
        parseDraft={parseMinScoreDraft}
        invalidMessage="Enter a whole number from 0 to 100"
        onApply={(min_score) => onChange({ min_score })}
      />
      <div className="flex flex-col gap-1">
        <label className="flex flex-col gap-1">
          Contract
          <select
            aria-describedby="contract-hint"
            value={filters.contract ?? ''}
            onChange={(event) =>
              onChange({
                contract:
                  event.target.value === 'b2b' || event.target.value === 'employment'
                    ? event.target.value
                    : null,
              })
            }
          >
            <option value="">Profile default</option>
            <option value="b2b">B2B</option>
            <option value="employment">Employment</option>
          </select>
        </label>
        <p id="contract-hint" className="text-sm text-slate-600">
          Affects only minimum salary and salary sorting.
        </p>
      </div>
      <details
        className="sm:col-span-2 lg:col-span-4"
        open={moreFiltersOpen}
        onToggle={(event) => setMoreFiltersOpen(event.currentTarget.open)}
      >
        <summary className="cursor-pointer font-medium">
          More filters{activeMoreFilters.length > 0 ? ` (${activeMoreFilters.length})` : ''}
        </summary>
        <div className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          <fieldset className="flex flex-col gap-1">
            <legend>Seniority</legend>
            {SENIORITY_OPTIONS.map((option) => (
              <label key={option.value} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={filters.seniority.includes(option.value)}
                  onChange={() =>
                    onChange({ seniority: toggleValue(filters.seniority, option.value) })
                  }
                />
                {option.label}
              </label>
            ))}
          </fieldset>
          <fieldset className="flex flex-col gap-1">
            <legend>Work mode</legend>
            {WORK_MODE_OPTIONS.map((option) => (
              <label key={option.value} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={filters.work_mode.includes(option.value)}
                  onChange={() =>
                    onChange({ work_mode: toggleValue(filters.work_mode, option.value) })
                  }
                />
                {option.label}
              </label>
            ))}
          </fieldset>
          {hidden.includes('status') ? null : (
            <fieldset className="flex flex-col gap-1">
              <legend>Status</legend>
              {STATUS_OPTIONS.map((option) => (
                <label key={option.value} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={filters.status.includes(option.value)}
                    onChange={() => onChange({ status: toggleValue(filters.status, option.value) })}
                  />
                  {option.label}
                </label>
              ))}
            </fieldset>
          )}
        </div>
      </details>
      {hidden.includes('include_inactive') ? null : (
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={filters.include_inactive}
            onChange={(event) => onChange({ include_inactive: event.target.checked })}
          />
          Include inactive
        </label>
      )}
      <label className="flex flex-col gap-1">
        Sort
        <select
          value={filters.sort}
          onChange={(event) => onChange({ sort: event.target.value as OfferSort })}
        >
          {SORT_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <button type="button" onClick={onClear}>
        Clear filters
      </button>
    </form>
  )
}

function toggleValue<T>(values: T[], value: T): T[] {
  return values.includes(value) ? values.filter((item) => item !== value) : [...values, value]
}

function TextFilter({
  label,
  value,
  onApply,
}: {
  label: string
  value: string
  onApply: (value: string) => void
}) {
  const [draft, setDraft] = useState(value)
  const [seenValue, setSeenValue] = useState(value)

  if (value !== seenValue) {
    setSeenValue(value)
    setDraft(value)
  }

  function apply() {
    if (draft !== value) {
      onApply(draft)
    }
  }

  return (
    <label className="flex flex-col gap-1">
      {label}
      <input
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={apply}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            event.preventDefault()
            apply()
          }
        }}
      />
    </label>
  )
}

function NumberFilter({
  label,
  value,
  min,
  max,
  parseDraft,
  invalidMessage,
  onApply,
}: {
  label: string
  value: number | null
  min: number
  max?: number
  parseDraft: (draft: string) => ParsedNumber
  invalidMessage: string
  onApply: (value: number | null) => void
}) {
  const [draft, setDraft] = useState(value === null ? '' : String(value))
  const [error, setError] = useState<string | null>(null)
  const [seenValue, setSeenValue] = useState(value)

  if (value !== seenValue) {
    setSeenValue(value)
    setDraft(value === null ? '' : String(value))
    setError(null)
  }

  function apply() {
    const parsed = parseDraft(draft)
    if (!parsed.ok) {
      setError(invalidMessage)
      return
    }
    setError(null)
    if (parsed.value !== value) {
      onApply(parsed.value)
    }
  }

  const errorId = `${label}-error`

  return (
    <div className="flex flex-col gap-1">
      <label className="flex flex-col gap-1">
        {label}
        <input
          type="number"
          min={min}
          max={max}
          step={1}
          value={draft}
          aria-invalid={error !== null}
          aria-describedby={error === null ? undefined : errorId}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={apply}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault()
              apply()
            }
          }}
        />
      </label>
      {error === null ? null : <p id={errorId}>{error}</p>}
    </div>
  )
}
