import type { OfferItem, OfferList } from '../api/types.ts'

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
