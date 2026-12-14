/**
 * The API contract. The backend implements exactly these shapes; `docs/api.md` describes them.
 * Field names are snake_case because they travel as JSON. Dates are ISO 8601 (`2021-03-03`).
 */

export type PackId = 'echr' | 'in-bns'

/** Label ids of the Convention pack: "2".."14" and "P1-1". */
export type ArticleId = string

export type Support = 'strong' | 'moderate' | 'weak'
export type ProvisionStatus = 'likely' | 'needs_review'

// ---------- graph evidence (names as in docs/graph-output.md) ----------

export interface PrecedentRoute {
  case: string
  similarity: number
}

export interface ConceptRoute {
  concept: string
  id: string
  article: ArticleId
  lift: number
  cases: number | null
  source: string | null
}

/** One graph candidate, the same object as `Candidate.as_dict()` in core/retrievers/graph.py. */
export interface GraphCandidate {
  article: ArticleId
  title: string
  score: number
  support: Support
  share_alleged: number
  share_violated: number
  prior: number
  lift: number
  cases_alleging: number
  seeds: number
  path: string
  evidence: string[]
  routes: {
    precedent: PrecedentRoute[]
    concepts: ConceptRoute[]
    rules: string[]
  }
}

/** One row of the evidence table over all label articles (`info["evidence_table"]`). */
export interface EvidenceRow {
  article: ArticleId
  title: string
  similar_alleging: number
  seeds: number
  share_alleged: number
  prior: number
  lift: number
  violated_among_them: number
  concepts: { concept: string; lift: number }[]
  evidence: string[]
}

// ---------- answer ----------

export type NodeKind = 'facts' | 'concept' | 'precedent' | 'article'

export interface PathNode {
  id: string
  kind: NodeKind
  /** Main text of the node, e.g. "“pre-trial detention”" or "Art. 5". */
  label: string
  /** Small text above (or below, for the article) the label, e.g. "Concept · lift 3.1×". */
  caption: string | null
  /** Source numbers cited on this node. */
  cites: number[]
  weak: boolean
}

export interface PathEdge {
  from: string
  to: string
  /** "engages", "alleged", or null. */
  label: string | null
  weak: boolean
}

/** One route from the facts to the provision. Every path starts at `facts` and ends at `article`. */
export interface GraphPath {
  nodes: PathNode[]
  edges: PathEdge[]
}

export type SourceKind = 'convention' | 'case' | 'protocol'

export interface Source {
  /** Citation number, unique within one analysis; `[n]` in answer text points here. */
  n: number
  kind: SourceKind
  /** `echr:<article>` or `case:<n>`. */
  id: string
  label: string
  text: string
  /** An official page, or `/cases/<n>` (a path on the API) for a past case. */
  url: string | null
  /** The graph node the citation resolved to before it was shown. */
  node: string
  /** The SelfGraph evidence record for a text; a past case is its own evidence. */
  evidence: string
}

/** A similar past case that alleged the article, and what the Court found on it. */
export interface Precedent {
  /** `case:<n>`. */
  id: string
  number: number
  similarity: number
  /** The paragraph of that case closest to these facts, shortened. */
  excerpt: string
  violation: boolean
  url: string
}

export interface Precedents {
  /** Alleged and found violated: the closest few. */
  supports: Precedent[]
  /** Alleged, but no violation found: the closest few. */
  against: Precedent[]
  supports_total: number
  against_total: number
  /** How many similar cases were read. */
  seeds: number
  /** The graph query the split comes from (ALLEGES and VIOLATES edges). */
  query: string
}

/** Something the model wrote that did not resolve, and was removed. */
export interface HiddenCitation {
  ref: string
  reason: string
}

export interface CitationCheck {
  /** Sources shown with this provision, each resolved in the graph. */
  verified: number
  hidden: HiddenCitation[]
}

/** One paragraph about the whole matter; its `[n]` markers point at the provisions' sources. */
export interface MatterSummaryText {
  text: string | null
  hidden: HiddenCitation[]
}

export interface RuleVersion {
  value: string
  valid_from: string | null
  valid_to: string | null
  /** Shown when this version is the one in force on the date being read. */
  note: string
  /** Shown when this version is the other one. */
  summary: string
}

/** A dated procedural rule, with every version so the UI can read it on any date. */
export interface DatedRule {
  id: string
  label: string
  provision: string
  unit: string
  versions: RuleVersion[]
}

export interface InForce {
  version: string
  valid_from: string
  valid_to: string | null
  notes: string
  /** A second date worth comparing with the matter date (the next change after it), or null. */
  compare_date: string | null
  rules: DatedRule[]
}

export interface Provision {
  id: ArticleId
  title: string
  status: ProvisionStatus
  /** The graph's support word; `confidence` in words, never a percentage. */
  confidence: Support
  /** Text with `[n]` citation markers, or null in a graph-only result. */
  answer: string | null
  /** Why counsel must decide, when `status` is `needs_review`. */
  review_reason: string | null
  /** What would settle it, when `status` is `needs_review`. */
  review_question: string | null
  /** Numbers behind the support word; null if the model named an article the graph did not. */
  graph: GraphCandidate | null
  paths: GraphPath[]
  sources: Source[]
  precedents: Precedents
  citations: CitationCheck
  in_force: InForce
}

export interface OutOfScopeProvision {
  id: ArticleId
  title: string
  note: string
}

export interface AnalyzeRequest {
  facts: string
  date: string
  pack: PackId
  /** `graph_only` skips the language model (used after it failed). */
  mode?: 'full' | 'graph_only'
}

export interface AnalyzeResponse {
  run_id: string
  /** The matter this run is saved in, or null. */
  matter_id: string | null
  created_at: string
  facts: string
  date: string
  pack: PackId
  mode: 'full' | 'graph_only'
  model: string | null
  graph_snapshot: string
  latency_ms: number
  provisions: Provision[]
  out_of_scope: OutOfScopeProvision[]
  evidence_table: EvidenceRow[]
  summary: MatterSummaryText | null
  /** Every document shown resolved in the graph, and every `[n]` has a source. */
  citations_verified: boolean
  /** Distinct documents shown (sources and precedents). */
  citation_count: number
  /** True when the answer is canned sample data, not an analysis of `facts`. */
  sample: boolean
}

export interface HealthResponse {
  status: 'ready' | 'waking'
  graph_snapshot: string | null
  nodes: number | null
  edges: number | null
}

export type ApiErrorCode =
  | 'llm_unavailable'
  | 'engine_unavailable'
  | 'pack_unavailable'
  | 'not_found'
  | 'bad_request'
  | 'unknown'

export interface ApiErrorBody {
  error: {
    code: ApiErrorCode
    message: string
    /** Reference the user can quote. */
    ref: string
    at: string
  }
}

// ---------- matters ----------

export type MatterStatus = 'Intake' | 'Drafting application' | 'Filed' | 'Awaiting judgment'
export type Forum = 'ECtHR' | 'Domestic'

export interface MatterSummary {
  id: string
  title: string
  forum: Forum
  relevant_date: string
  opened: string
  assignee: string
  status: MatterStatus
  next_hearing: string | null
  law_changes: number
  open_reviews: number
  pack: PackId
  /** Start of the facts, for search. */
  facts_excerpt: string
}

export interface MatterStats {
  open: number
  with_law_changes: number
  awaiting_review: number
  hearings_60d: number
}

export interface MattersResponse {
  matters: MatterSummary[]
  stats: MatterStats
}

export interface NewMatter {
  title: string
  facts: string
  relevant_date: string
  pack: PackId
  run_id?: string
}

export type MatterPatch = Partial<
  Pick<MatterSummary, 'title' | 'status' | 'assignee' | 'next_hearing'>
>

export interface AnalysisSummary {
  run_id: string
  number: number
  created_at: string
  superseded: boolean
  chips: { label: string; tone: 'ok' | 'warn' | 'muted' }[]
}

export interface MatterNote {
  id: string
  by: string
  at: string
  text: string
}

export interface AuditEvent {
  id: string
  at: string
  event: string
  detail: string | null
  /** Model and graph used, or "Human decision". */
  built_with: string
  built_with_detail: string | null
  sources: string[]
  by: string
}

export interface MatterDetail extends MatterSummary {
  facts: string
  analyses: AnalysisSummary[]
  notes: MatterNote[]
  audit: AuditEvent[]
}

export interface LawChange {
  date: string
  provision: string
  title: string
  text: string | null
  source_label: string
  source_url: string
  affects: boolean
}

export interface LawWatchResponse {
  since_opened: LawChange[]
  earlier: LawChange[]
}

export type VerifyDecision = 'verified' | 'kept' | 'removed'

export interface VerifyRequest {
  provision_id: ArticleId
  decision: VerifyDecision
  reason?: string
  by: string
}

// ---------- past cases and packs ----------

export interface CaseDetail {
  id: string
  number: number
  /** The facts paragraphs as LexGLUE has them. */
  facts: string[]
  alleged: ArticleId[]
  violated: ArticleId[]
  source: string
}

export interface PackMapping {
  offence: string
  ipc: string[]
  bns: string[]
  change: 'renumbered' | 'changed' | 'new' | 'deleted'
  summary: string
}

export interface IndiaPack {
  /** The day the Bharatiya Nyaya Sanhita came into force. */
  effective_from: string
  /** True while the rows are illustrative, not read from the sourced table. */
  sample: boolean
  source_label: string
  source_url: string
  rows: PackMapping[]
}

// ---------- benchmark ----------

export type Task = 'B' | 'A'
export type SystemId = 'graph' | 'rag' | 'llm_only'

export interface Score {
  system: SystemId
  name: string
  detail: string
  micro: number
  macro: number
  /** 95% bootstrap intervals. */
  ci_micro: [number, number]
  ci_macro: [number, number]
}

/** `system` minus `against`, paired on the same cases; p is one-sided. */
export interface Comparison {
  system: SystemId
  against: SystemId
  delta_micro: number
  ci_micro: [number, number]
  p_micro: number
  delta_macro: number
  ci_macro: [number, number]
  p_macro: number
}

export interface TaskBoard {
  task: Task
  scores: Score[]
  comparisons: Comparison[]
}

/** One line of the graph evidence block the model read for an example case. */
export interface CaseCandidate {
  article: ArticleId
  lift: number
  line: string
}

export interface ExplorerCase {
  id: number
  title: string
  summary: string
  facts_excerpt: string
  gold: ArticleId[]
  graph: ArticleId[]
  rag: ArticleId[]
  candidates: CaseCandidate[]
  verdict: string
}

export interface AsofQuestion {
  id: string
  date: string
  question: string
  answer: string
  unit: string
  source: string
  graph_correct: boolean | null
  rag_correct: boolean | null
}

export interface AsofTrack {
  status: 'pending' | 'done'
  questions_total: number
  model: string
  graph_correct: number | null
  rag_correct: number | null
  examples: AsofQuestion[]
}

export interface AblationStep {
  name: string
  detail: string
  micro: number
  role: 'step' | 'frozen' | 'dropped'
}

export interface Efficiency {
  tokens: Record<SystemId, number>
  /** Measured on development cases. */
  retrieval_p50_s: { graph: number; rag: number }
  cost_per_1k_usd: Record<SystemId, number>
  /** Wall time of the model call alone, on the test cases. */
  model_p50_s: Record<SystemId, number>
  model_p95_s: Record<SystemId, number>
  graph_build_usd: number
  graph_rebuild_minutes: number
}

export interface PublishedResult {
  system: string
  source: string
  micro: number
  macro: number
}

export interface BenchmarkResponse {
  split: 'dev' | 'test'
  cases: number
  model: string
  test_status: 'pending' | 'done'
  test_cases_planned: number
  boards: TaskBoard[]
  /** The same three systems on development cases, kept visible next to the test result. */
  dev: { cases: number; boards: TaskBoard[] }
  explorer: ExplorerCase[]
  asof: AsofTrack
  ablation: {
    cases: number
    axis_min: number
    axis_max: number
    delta_micro: number
    p_micro: number
    /** The same delta on the cases that were not used to choose the settings. */
    held_out_delta_micro: number
    held_out_cases: number
    steps: AblationStep[]
  }
  efficiency: Efficiency
  published: PublishedResult[]
  graph_snapshot: { date: string; nodes: number; edges: number }
}
