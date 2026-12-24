/** Typed boundary between the React workspace and the FastAPI backend. */

export interface ApiStatus {
  code: string
  title: string
  grade_max: number
  grade_labels: Record<string, string>
  attribution: string
  connected: boolean
  mode_label: string
  total_rubrics: number
  total_remedies: number
  linked_remedies: number
  total_mappings: number
}

export interface Chapter {
  rubric_id: number
  name: string
}

export interface Rubric {
  rubric_id: number
  name: string
  parent_id: number | null
  path: string
  has_children?: boolean
  score?: number
  chapter?: string
  depth?: number
  sort_order?: number
  match_rank?: number
  repertory_code?: string
}

export interface RemedyResult {
  remedy_id: number
  abbreviation: string
  full_name: string
  coverage: string
  coverage_count: number
  coverage_pct: number
  total_score: number
  details: string
  grid_vals: Record<number, number>
  has_materia_medica?: boolean
  materia_summary?: string | null
  common_name?: string | null
  kingdom?: string | null
}

export interface SelectedRubric {
  rubric_id: number
  name: string
  path: string
}

export interface RepertorizationResult {
  remedies: RemedyResult[]
  rubrics: SelectedRubric[]
  total_selected?: number
  weights_used?: Record<string, number>
}

export interface AnalysisRubricInput {
  rubric_id: number
  /** 1 to 4. The points a rubric gives are multiplied by this. */
  importance: number
  /** A remedy that does not cover this rubric is left out. */
  eliminative: boolean
}

export interface AnalysisRubric extends AnalysisRubricInput {
  path: string
  repertory: string
  /** The same symptom in another book, checked by a person. */
  equivalents: { rubric_id: number; repertory: string; path: string }[]
}

export interface AnalysisEvidence {
  rubric_id: number
  grade: number
  grade_max: number
}

export interface AnalysisCell {
  rubric_id: number
  evidence: Record<string, AnalysisEvidence>
  base: number
  agree: number
  s: number
}

export interface AnalysisRemedy {
  remedy: { remedy_id: number; abbrev: string; full_name: string }
  coverage: number
  coverage_total: number
  score: number
  agreement_avg: number
  /** Only the rubrics that this remedy covers. */
  per_rubric: AnalysisCell[]
  has_mm: string[]
}

export interface AnalysisResult {
  repertories: string[]
  repertory_weights: Record<string, number>
  agreement_bonus: number
  rubrics: AnalysisRubric[]
  /** Pairs of chosen rubrics that are the same symptom in two books. */
  overlaps: [number, number][]
  remedies: AnalysisRemedy[]
}

export interface RemedyDetails {
  remedy_id: number
  abbreviation: string
  full_name: string
  common_name: string | null
  kingdom: string | null
  has_materia_medica: boolean
  materia_summary: string | null
}

export interface RemedyRubric {
  rubric_id: number
  repertory_code: string
  chapter: string
  name: string
  path: string
  grade: number
}

export interface MMBook {
  book_id: number
  code: string
  title: string
  author: string
  year: number | null
  edition: string | null
  source_url: string | null
  attribution: string
  has_sections: boolean
  monograph_count: number
}

export interface MMIndexEntry {
  monograph_id: number
  remedy_id: number | null
  abbreviation: string | null
  title: string
  common_name: string | null
  sort_order: number
}

export interface MMSection {
  section_key: string
  section_title: string
  ordinal: number
  body_html: string
  body_text: string
}

export interface MMMonograph {
  monograph_id: number
  book_code: string
  book_title: string
  attribution: string
  remedy_id: number | null
  abbreviation: string | null
  title: string
  common_name: string | null
  source_url: string | null
  sections: MMSection[]
}

export interface RemedyIndexItem {
  remedy_id: number
  abbreviation: string
  full_name: string
  common_name: string | null
  kingdom: string | null
}

export interface MMSearchHit {
  monograph_id: number
  remedy_id: number | null
  abbreviation: string | null
  remedy_name: string | null
  monograph_title: string
  book_code: string
  book_title: string
  section_key: string
  section_title: string
  headline: string
  rank: number
}

export interface MMCompareRow {
  remedy_id: number
  abbreviation: string
  full_name: string
  book_code: string
  monograph_title: string
  section_key: string | null
  section_title: string | null
  body_html: string | null
  body_text: string | null
  ordinal: number | null
}

export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`API request failed (${status})`)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    throw new ApiError(response.status)
  }
  return (await response.json()) as T
}

// React StrictMode intentionally replays mount effects in the development build.
// Reuse only an in-flight GET so duplicate initial status/chapter requests share one DB call.
const inFlightGets = new Map<string, Promise<unknown>>()

function get<T>(path: string): Promise<T> {
  const existing = inFlightGets.get(path)
  if (existing) return existing as Promise<T>
  const pending = request<T>(path).finally(() => inFlightGets.delete(path))
  inFlightGets.set(path, pending)
  return pending
}

export const api = {
  status: (code = 'KENT') => get<ApiStatus>(`/api/v1/repertories/${encodeURIComponent(code)}/status`),
  chapters: (code = 'KENT') => get<Chapter[]>(`/api/v1/repertories/${encodeURIComponent(code)}/chapters`),
  children: (parentId: number, code = 'KENT') =>
    get<Rubric[]>(`/api/v1/repertories/${encodeURIComponent(code)}/rubrics/${parentId}/children`),
  rubric: (rubricId: number, code = 'KENT') => get<Rubric>(`/api/v1/repertories/${encodeURIComponent(code)}/rubrics/${rubricId}`),
  searchRubrics: (query: string, limit = 40, code = 'KENT') =>
    get<Rubric[]>(`/api/v1/repertories/${encodeURIComponent(code)}/rubrics/search?q=${encodeURIComponent(query)}&limit=${limit}`),
  repertorize: (rubricIds: number[], weights: Record<number, number>, code = 'KENT') =>
    request<RepertorizationResult>(`/api/v1/repertories/${encodeURIComponent(code)}/repertorize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rubric_ids: rubricIds, weights }),
    }),
  analyse: (rubrics: AnalysisRubricInput[], repertories: string[]) =>
    request<AnalysisResult>('/api/v1/analysis', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: 'combined', repertories, rubrics }),
    }),
  remedy: (remedyId: number, code = 'KENT') =>
    get<RemedyDetails>(`/api/v1/repertories/${encodeURIComponent(code)}/remedies/${remedyId}`),
  remedyRubrics: (remedyId: number, code = 'KENT') => get<RemedyRubric[]>(`/api/v1/remedies/${remedyId}/rubrics?repertory=${encodeURIComponent(code)}&limit=30`),
  mmBooks: () => get<MMBook[]>('/api/v1/mm/books'),
  mmBookIndex: (code: string, letter?: string) =>
    get<MMIndexEntry[]>(`/api/v1/mm/books/${encodeURIComponent(code)}/index${letter ? `?letter=${encodeURIComponent(letter)}` : ''}`),
  searchRemedies: (query: string, limit = 100) =>
    get<RemedyIndexItem[]>(`/api/v1/remedies?q=${encodeURIComponent(query)}&limit=${limit}`),
  mmMonographs: (remedyId: number, bookCode?: string) =>
    get<MMMonograph[]>(`/api/v1/mm/remedies/${remedyId}${bookCode ? `?books=${encodeURIComponent(bookCode)}` : ''}`),
  mmMonographByTitle: (bookCode: string, title: string) =>
    get<MMMonograph>(`/api/v1/mm/books/${encodeURIComponent(bookCode)}/monographs/${encodeURIComponent(title)}`),
  searchMM: (query: string, options: { books?: string[]; sections?: string[]; page?: number; pageSize?: number } = {}) => {
    const params = new URLSearchParams({ q: query, page: String(options.page ?? 1), page_size: String(options.pageSize ?? 20) })
    if (options.books?.length) params.set('books', options.books.join(','))
    if (options.sections?.length) params.set('sections', options.sections.join(','))
    return get<MMSearchHit[]>(`/api/v1/mm/search?${params.toString()}`)
  },
  compareMM: (options: { remedies?: number[]; remedy?: number; book?: string; books?: string[] }) => {
    const params = new URLSearchParams()
    if (options.remedies?.length) params.set('remedies', options.remedies.join(','))
    if (options.remedy) params.set('remedy', String(options.remedy))
    if (options.book) params.set('book', options.book)
    if (options.books?.length) params.set('books', options.books.join(','))
    return get<MMCompareRow[]>(`/api/v1/mm/compare?${params.toString()}`)
  },
}
