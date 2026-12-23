import type {
  OfferDetail,
  OfferItem,
  OfferList,
  ProfileBody,
  ProviderOut,
  SyncRunOut,
} from '../api/types.ts'

export function offerItem(overrides: Partial<OfferItem> = {}): OfferItem {
  return {
    id: 12,
    title: 'C++ Technical Lead',
    company: 'Example Robotics',
    url: 'https://justjoin.it/job-offer/cpp-technical-lead',
    source: 'jjit_mcp',
    seniority: 'lead',
    work_mode: 'remote',
    locations: ['warszawa'],
    skills: [
      { name: 'c++', level: 'required' },
      { name: 'python', level: 'required' },
    ],
    salaries: [{ contract: 'b2b', min_pln_month: 28000, max_pln_month: 35000 }],
    published_at: '2026-12-01T09:00:00Z',
    score: 95,
    status: 'saved',
    group_key: '3f9c:lead',
    duplicate_count: 1,
    live: true,
    duplicates: null,
    ...overrides,
  }
}

export function offerList(overrides: Partial<OfferList> = {}): OfferList {
  return {
    items: [offerItem()],
    total: 1,
    page: 1,
    page_size: 25,
    ...overrides,
  }
}

export function offerDetail(overrides: Partial<OfferDetail> = {}): OfferDetail {
  const item = offerItem()
  return {
    ...item,
    score: {
      total: 95,
      version: '1',
      breakdown: [
        {
          criterion: 'technology',
          points: 29.75,
          max: 35,
          reason: "required skills known 3/4 (missing rust); profile core skills 2/2",
        },
        {
          criterion: 'role_seniority',
          points: 25,
          max: 25,
          reason: "seniority lead in profile; title contains 'technical lead'",
        },
        { criterion: 'salary', points: 20, max: 20, reason: 'b2b max 35000 ≥ 25000' },
        { criterion: 'work_mode', points: 15, max: 15, reason: 'remote' },
        { criterion: 'location', points: 5, max: 5, reason: 'remote (neutral)' },
      ],
    },
    duplicates: [
      {
        id: 31,
        source: 'sample_other',
        url: 'https://example.com/duplicate',
      },
    ],
    description: 'Build the trading engine.',
    first_seen_at: '2026-12-01T09:00:00Z',
    last_seen_at: '2026-12-10T09:00:00Z',
    note: 'Sent CV',
    ...overrides,
  }
}

export function profileBody(overrides: Partial<ProfileBody> = {}): ProfileBody {
  return {
    required_skills: ['c++', 'python'],
    nice_skills: ['cmake', 'linux', 'docker'],
    avoid_skills: ['php'],
    target_roles: ['tech lead', 'technical lead', 'architect', 'software engineer'],
    seniority: ['senior', 'lead', 'principal'],
    min_salary_pln_month: 25000,
    preferred_contract: 'b2b',
    remote_ok: true,
    locations: ['warszawa'],
    excluded_companies: [],
    excluded_keywords: ['embedded automotive'],
    weights: { technology: 35, role_seniority: 25, salary: 20, work_mode: 15, location: 5 },
    ...overrides,
  }
}

export function providers(): ProviderOut[] {
  return [
    { name: 'mock', snapshot: true, options: [] },
    { name: 'json', snapshot: false, options: ['file'] },
  ]
}

export function syncRun(overrides: Partial<SyncRunOut> = {}): SyncRunOut {
  return {
    id: 7,
    provider: 'json',
    sources: ['jjit_mcp'],
    status: 'succeeded',
    fetched: 10,
    created: 8,
    updated: 2,
    unchanged: 0,
    deactivated: 0,
    errors: [],
    started_at: '2026-12-13T09:00:00Z',
    finished_at: '2026-12-13T09:00:01Z',
    ...overrides,
  }
}
