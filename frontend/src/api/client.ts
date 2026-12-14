import benchmark from '../../../backend/app/data/benchmark.json'
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  ApiErrorBody,
  ApiErrorCode,
  AuditEvent,
  BenchmarkResponse,
  CaseDetail,
  HealthResponse,
  IndiaPack,
  LawWatchResponse,
  MatterDetail,
  MatterNote,
  MatterPatch,
  MattersResponse,
  NewMatter,
  VerifyRequest,
} from './types'

export interface Api {
  health(): Promise<HealthResponse>
  analyze(request: AnalyzeRequest, signal?: AbortSignal): Promise<AnalyzeResponse>
  getAnalysis(runId: string): Promise<AnalyzeResponse>
  verify(runId: string, request: VerifyRequest): Promise<AuditEvent>
  listMatters(): Promise<MattersResponse>
  createMatter(matter: NewMatter): Promise<MatterDetail>
  getMatter(id: string): Promise<MatterDetail>
  updateMatter(id: string, patch: MatterPatch): Promise<MatterDetail>
  addNote(id: string, note: { by: string; text: string }): Promise<MatterNote>
  lawWatch(id: string): Promise<LawWatchResponse>
  benchmark(): Promise<BenchmarkResponse>
  getCase(number: number): Promise<CaseDetail>
  indiaPack(): Promise<IndiaPack>
}

export class ApiError extends Error {
  readonly code: ApiErrorCode
  readonly ref: string
  readonly at: string

  constructor(body: ApiErrorBody['error']) {
    super(body.message)
    this.name = 'ApiError'
    this.code = body.code
    this.ref = body.ref
    this.at = body.at
  }
}

function localError(code: ApiErrorCode, message: string): ApiError {
  return new ApiError({ code, message, ref: '-', at: new Date().toISOString() })
}

/** The real backend. Selected when `VITE_API_URL` is set. */
export function httpApi(base: string): Api {
  const root = base.replace(/\/$/, '')

  async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
    let response: Response
    try {
      response = await fetch(root + path, {
        ...init,
        headers: init.body ? { 'content-type': 'application/json' } : undefined,
      })
    } catch (error) {
      if (init.signal?.aborted) throw error
      throw localError('engine_unavailable', 'The engine did not respond.')
    }
    const body: unknown = await response.json().catch(() => null)
    if (!response.ok) {
      const known = (body as ApiErrorBody | null)?.error
      throw known ? new ApiError(known) : localError('unknown', `HTTP ${response.status}`)
    }
    return body as T
  }

  const send = <T>(method: string, path: string, body: unknown, signal?: AbortSignal) =>
    call<T>(path, { method, body: JSON.stringify(body), signal })
  const enc = encodeURIComponent

  return {
    health: () => call('/health'),
    analyze: (request, signal) => send('POST', '/analyze', request, signal),
    getAnalysis: (runId) => call(`/analyses/${enc(runId)}`),
    verify: (runId, request) => send('POST', `/audit/${enc(runId)}/verify`, request),
    listMatters: () => call('/matters'),
    createMatter: (matter) => send('POST', '/matters', matter),
    getMatter: (id) => call(`/matters/${enc(id)}`),
    updateMatter: (id, patch) => send('PATCH', `/matters/${enc(id)}`, patch),
    addNote: (id, note) => send('POST', `/matters/${enc(id)}/notes`, note),
    lawWatch: (id) => call(`/matters/${enc(id)}/law-watch`),
    // Read from the build, so the public pages never wait for a sleeping server.
    benchmark: () => Promise.resolve(benchmark as BenchmarkResponse),
    getCase: (number) => call(`/cases/${number}`),
    indiaPack: () => call('/packs/in-bns'),
  }
}
