/**
 * The mock backend: canned sample data in the exact shapes of `types.ts`.
 *
 * The Ilyin matter, its quotes and the other matters are illustrative. Benchmark numbers are the
 * real development results (bench/results/dev.md, graph_ablation.md, asof.md). "Stare graph" is the
 * frozen `graph_rag` system: vector RAG's context plus a block of graph evidence.
 */
import { ApiError, type Api } from './client'
import { SAMPLE_DATE, SAMPLE_FACTS } from './sample'
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  ApiErrorCode,
  AuditEvent,
  BenchmarkResponse,
  EvidenceRow,
  GraphCandidate,
  GraphPath,
  InForce,
  LawChange,
  MatterDetail,
  MatterStats,
  MatterSummary,
  Provision,
  Source,
  SourceKind,
  Support,
} from './types'

const SNAPSHOT = { date: '2026-12-13', nodes: 9338, edges: 24536 }
const MODEL = 'Gemini 3.5 Flash-Lite'
const CONVENTION_URL = 'https://www.echr.coe.int/documents/d/echr/convention_ENG'
const P14_URL = 'https://www.echr.coe.int/documents/d/echr/Library_Collection_P14_ETS194E_ENG'
const P15_URL = 'https://www.echr.coe.int/documents/d/echr/Protocol_15_ENG'
/** The day the sample data was written; matter statistics are counted from it. */
const TODAY = '2026-12-13'
const NOW = `${TODAY}T15:10:00+05:30`

const clone = <T>(value: T): T => structuredClone(value)

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(signal.reason)
    const timer = setTimeout(resolve, ms)
    signal?.addEventListener(
      'abort',
      () => {
        clearTimeout(timer)
        reject(signal.reason)
      },
      { once: true },
    )
  })
}

function fail(code: ApiErrorCode, message: string): never {
  throw new ApiError({ code, message, ref: 'req_7f2c91', at: NOW })
}

// ---------- the sample analysis ----------

function source(n: number, kind: SourceKind, id: string, label: string, text: string): Source {
  // The case quotes are illustrative, so they do not link to a real record.
  return { n, kind, id, label, text, url: kind === 'convention' ? CONVENTION_URL : null }
}

const SOURCES = {
  art5: source(1, 'convention', 'echr:5', 'Convention text · Article 5 §§ 3–4', '“Everyone arrested or detained … shall be entitled to trial within a reasonable time or to release pending trial.” “Everyone who is deprived of his liberty … shall be entitled to take proceedings by which the lawfulness of his detention shall be decided speedily by a court …”'),
  case4211: source(2, 'case', 'case:4211', 'Past case · LexGLUE #4211 · similarity 0.41 · alleged Articles 5 and 6', '“The applicant’s detention was extended on four occasions. Each time the court referred to the gravity of the charges and did not examine his individual circumstances.”'),
  case917: source(3, 'case', 'case:917', 'Past case · LexGLUE #917 · similarity 0.38 · alleged Article 5', '“His appeals against the detention orders were dismissed in summary form, without a hearing and without reasons being given.”'),
  art10: source(4, 'convention', 'echr:10', 'Convention text · Article 10 § 1', '“Everyone has the right to freedom of expression. This right shall include freedom to hold opinions and to receive and impart information and ideas without interference by public authority …”'),
  case30: source(5, 'case', 'case:30', 'Past case · LexGLUE #30 · similarity 0.33 · alleged Articles 10 and 5', '“The applicant, the editor of a local newspaper, was detained two days after publishing a series of reports on the conduct of the regional administration.”'),
  art6: source(6, 'convention', 'echr:6', 'Convention text · Article 6 § 3(c)', '“Everyone charged with a criminal offence has the following minimum rights: … to defend himself in person or through legal assistance of his own choosing …”'),
  case2290: source(7, 'case', 'case:2290', 'Past case · LexGLUE #2290 · similarity 0.36 · alleged Articles 6 and 5', '“The applicant was questioned by the police without a lawyer during the first two days of his custody. The trial court later relied on those statements.”'),
}

interface Mid {
  kind: 'concept' | 'precedent'
  label: string
  caption: string
  cites: number[]
  edge: string
  weak?: boolean
}

function paths(article: string, support: Support, mids: Mid[]): GraphPath[] {
  const end = `article:${article}`
  return mids.map((mid) => {
    const id = `${mid.kind}:${article}`
    const weak = mid.weak ?? false
    return {
      nodes: [
        { id: 'facts', kind: 'facts', label: 'Facts', caption: null, cites: [], weak: false },
        { id, kind: mid.kind, label: mid.label, caption: mid.caption, cites: mid.cites, weak },
        { id: end, kind: 'article', label: `Art. ${article}`, caption: `${support} support`, cites: [], weak: support === 'weak' },
      ],
      edges: [
        { from: 'facts', to: id, label: null, weak: false },
        { from: id, to: end, label: mid.edge, weak },
      ],
    }
  })
}

function candidate(
  numbers: Omit<GraphCandidate, 'routes' | 'seeds' | 'evidence'>,
  concept: { name: string; lift: number; cases: number },
  precedent: [number, number][],
): GraphCandidate {
  const echr = `echr:${numbers.article}`
  return {
    ...numbers,
    seeds: 50,
    evidence: [...precedent.map(([id]) => `case:${id}`), echr],
    routes: {
      precedent: precedent.map(([id, similarity]) => ({ case: `case:${id}`, similarity })),
      concepts: [
        {
          concept: concept.name,
          id: `concept:${concept.name.replaceAll(' ', '-')}`,
          article: numbers.article,
          lift: concept.lift,
          cases: concept.cases,
          source: echr,
        },
      ],
      rules: [],
    },
  }
}

function inForce(date: string): InForce {
  const beforeP15 = date < '2021-08-01'
  return {
    version: `Convention as amended by Protocol No. ${beforeP15 ? 14 : 15}`,
    valid_from: beforeP15 ? '2010-06-01' : '2021-08-01',
    valid_to: beforeP15 ? '2021-07-31' : null,
    notes: 'The four-month filing limit applies to final domestic decisions from 1 February 2022.',
    compare_date: date < '2022-02-01' ? '2022-03-01' : '2022-01-28',
    rules: [
      {
        id: 'filing-limit',
        label: 'Filing limit',
        provision: 'Article 35 § 1',
        unit: 'months',
        versions: [
          { value: '6', valid_from: null, valid_to: '2022-01-31', note: 'From the final domestic decision.', summary: 'The original rule.' },
          { value: '4', valid_from: '2022-02-01', valid_to: null, note: 'Protocol No. 15, for final decisions from 1 Feb 2022.', summary: 'For final decisions from 1 Feb 2022, Protocol No. 15.' },
        ],
      },
    ],
  }
}

function provisions(date: string): Provision[] {
  const in_force = inForce(date)
  return [
    {
      id: '5',
      title: 'Right to liberty and security',
      status: 'likely',
      confidence: 'strong',
      answer: 'Fourteen months of pre-trial detention with no review of its lawfulness, and release requests refused without reasons, engage the right to trial within a reasonable time or release [1], and the right to a speedy court review of detention [1][2][3].',
      review_reason: null,
      review_question: null,
      graph: candidate(
        {
          article: '5', title: 'Right to liberty and security', score: 1.62, support: 'strong',
          share_alleged: 0.58, share_violated: 0.44, prior: 0.18, lift: 3.2, cases_alleging: 27,
          path: '27 of 50 most similar past cases alleged it (weighted 58% vs 18% of all cases, lift 3.2x); facts mention "pre-trial detention" (Convention text, lift 3.1x)',
        },
        { name: 'pre-trial detention', lift: 3.1, cases: 412 },
        [[4211, 0.41], [917, 0.38]],
      ),
      paths: paths('5', 'strong', [
        { kind: 'concept', label: '“pre-trial detention”', caption: 'Concept · lift 3.1×', cites: [1], edge: 'engages' },
        { kind: 'precedent', label: '27 of 50 similar cases', caption: 'Precedent · lift 3.2×', cites: [2, 3], edge: 'alleged' },
      ]),
      sources: [SOURCES.art5, SOURCES.case4211, SOURCES.case917],
      in_force,
    },
    {
      id: '10',
      title: 'Freedom of expression',
      status: 'likely',
      confidence: 'moderate',
      answer: 'The arrest followed articles criticising the regional government: an interference with a journalist’s freedom to impart information and ideas [4][5].',
      review_reason: null,
      review_question: null,
      graph: candidate(
        {
          article: '10', title: 'Freedom of expression', score: 0.82, support: 'moderate',
          share_alleged: 0.103, share_violated: 0.07, prior: 0.049, lift: 2.1, cases_alleging: 11,
          path: '11 of 50 most similar past cases alleged it (weighted 10% vs 5% of all cases, lift 2.1x); facts mention "publishing articles" (Convention text, lift 2.4x)',
        },
        { name: 'publishing articles', lift: 2.4, cases: 96 },
        [[30, 0.33]],
      ),
      paths: paths('10', 'moderate', [
        { kind: 'concept', label: '“publishing articles”', caption: 'Concept · lift 2.4×', cites: [4], edge: 'engages' },
        { kind: 'precedent', label: '11 of 50 similar cases', caption: 'Precedent · lift 2.1×', cites: [5], edge: 'alleged' },
      ]),
      sources: [SOURCES.art10, SOURCES.case30],
      in_force,
    },
    {
      id: '6',
      title: 'Right to a fair trial',
      status: 'needs_review',
      confidence: 'weak',
      answer: 'The applicant was denied a lawyer for the first 48 hours of detention. The right to legal assistance can apply before trial where early restrictions affect the overall fairness of the proceedings [6][7].',
      review_reason: 'The model predicts Article 6, but the graph does not back it: similar past cases allege Article 6 less often than the average case. When the two disagree, Stare asks counsel to decide.',
      review_question: 'What would settle it: whether criminal charges followed the arrest, and whether anything said in the first 48 hours was used later.',
      graph: candidate(
        {
          article: '6', title: 'Right to a fair trial', score: 0.31, support: 'weak',
          share_alleged: 0.28, share_violated: 0.17, prior: 0.604, lift: 0.46, cases_alleging: 14,
          path: '14 of 50 most similar past cases alleged it (weighted 28% vs 60% of all cases, lift 0.5x); facts mention "access to a lawyer" (Convention text, lift 1.4x)',
        },
        { name: 'access to a lawyer', lift: 1.4, cases: 238 },
        [[2290, 0.36]],
      ),
      paths: paths('6', 'weak', [
        { kind: 'concept', label: '“access to a lawyer”', caption: 'Concept · lift 1.4×', cites: [6], edge: 'engages' },
        { kind: 'precedent', label: '14 of 50 similar cases', caption: 'Precedent · lift 0.5×', cites: [7], edge: 'alleged', weak: true },
      ]),
      sources: [SOURCES.art6, SOURCES.case2290],
      in_force,
    },
  ]
}

type EvidenceTuple = [string, string, number, number, number, [string, number][], number]

const EVIDENCE: EvidenceRow[] = (
  [
    ['2', 'Right to life', 2, 0.069, 0.4, [], 1],
    ['3', 'Prohibition of torture', 9, 0.193, 0.7, [], 6],
    ['5', 'Liberty and security', 27, 0.18, 3.2, [['pre-trial detention', 3.1], ['lawfulness of detention', 2.6]], 21],
    ['6', 'Fair trial', 14, 0.604, 0.46, [['access to a lawyer', 1.4]], 8],
    ['8', 'Private and family life', 5, 0.117, 0.6, [], 2],
    ['9', 'Thought, conscience and religion', 0, 0.009, 0, [], 0],
    ['10', 'Freedom of expression', 11, 0.049, 2.1, [['publishing articles', 2.4]], 7],
    ['11', 'Assembly and association', 1, 0.018, 0.9, [], 0],
    ['14', 'Prohibition of discrimination', 1, 0.049, 0.3, [], 0],
    ['P1-1', 'Protection of property', 2, 0.173, 0.2, [], 1],
  ] as EvidenceTuple[]
).map(([article, title, similar_alleging, prior, lift, concepts, violated_among_them]) => ({
  article,
  title,
  similar_alleging,
  seeds: 50,
  share_alleged: Math.round(prior * lift * 1000) / 1000,
  prior,
  lift,
  violated_among_them,
  concepts: concepts.map(([concept, conceptLift]) => ({ concept, lift: conceptLift })),
  evidence: [`echr:${article.toLowerCase()}`],
}))

function analysis(request: AnalyzeRequest, runId: string): AnalyzeResponse {
  const graphOnly = request.mode === 'graph_only'
  const found = provisions(request.date)
  return {
    run_id: runId,
    matter_id: matters.find((m) => m.analyses.some((a) => a.run_id === runId))?.id ?? null,
    created_at: `${TODAY}T14:02:00+05:30`,
    facts: request.facts,
    date: request.date,
    pack: request.pack,
    mode: graphOnly ? 'graph_only' : 'full',
    model: graphOnly ? null : MODEL,
    graph_snapshot: SNAPSHOT.date,
    latency_ms: graphOnly ? 410 : 2350,
    provisions: graphOnly
      ? found.map((p) => ({
          ...p,
          status: 'needs_review',
          answer: null,
          review_reason: 'Graph-only result: no language model checked these facts, so treat this provision as needing review.',
          review_question: null,
        }))
      : found,
    out_of_scope: [
      {
        id: '18',
        title: 'Limitation on use of restrictions',
        note: 'This article is outside the 10 articles the ECHR pack is tested on, so Stare does not rank it. Check it by hand if the detention may have had an ulterior purpose, such as silencing criticism.',
      },
    ],
    evidence_table: EVIDENCE,
    sample: true,
  }
}

// ---------- matters ----------

const CHANGE_LOG: Omit<LawChange, 'affects' | 'text'>[] = [
  { date: '2022-02-01', provision: 'Article 35 § 1', title: 'Filing limit cut from 6 to 4 months', source_label: 'Protocol No. 15, Article 4', source_url: P15_URL },
  { date: '2021-08-01', provision: 'Preamble', title: 'Protocol No. 15 in force', source_label: 'Protocol No. 15, Article 1', source_url: P15_URL },
  { date: '2010-06-01', provision: 'Article 35 § 3(b)', title: '“Significant disadvantage” test added', source_label: 'Protocol No. 14', source_url: P14_URL },
]

type SummaryInput = Pick<MatterSummary, 'id' | 'title' | 'relevant_date' | 'opened' | 'assignee' | 'status'> & Partial<MatterSummary>

function summary(input: SummaryInput): MatterSummary {
  return {
    forum: 'ECtHR',
    next_hearing: null,
    law_changes: 0,
    open_reviews: 0,
    pack: 'echr',
    facts_excerpt: '',
    ...input,
  }
}

function bare(input: SummaryInput, facts: string): MatterDetail {
  return { ...summary(input), facts, facts_excerpt: facts, analyses: [], notes: [], audit: [] }
}

const matters: MatterDetail[] = [
  {
    ...summary({ id: 'ilyin', title: 'Ilyin v. [Respondent State]', relevant_date: SAMPLE_DATE, opened: '2022-01-12', assignee: 'A. Novak', status: 'Drafting application', law_changes: 1, facts_excerpt: SAMPLE_FACTS }),
    facts: SAMPLE_FACTS,
    analyses: [
      {
        run_id: 'run_ilyin_03',
        number: 3,
        created_at: '2026-12-13T14:02:00+05:30',
        superseded: false,
        chips: [
          { label: 'Art. 5 verified', tone: 'ok' },
          { label: 'Art. 10 likely', tone: 'ok' },
          { label: 'Art. 6 kept by counsel', tone: 'muted' },
        ],
      },
      {
        run_id: 'run_ilyin_02',
        number: 2,
        created_at: '2026-12-10T11:47:00+05:30',
        superseded: true,
        chips: [
          { label: 'Art. 5 likely', tone: 'ok' },
          { label: 'Art. 6 review', tone: 'warn' },
        ],
      },
    ],
    notes: [
      { id: 'note_1', by: 'A. Novak', at: '2026-12-13T15:08:00+05:30', text: 'Client confirms charges were brought on 5 March 2021, so Article 6 stays. Final domestic decision: Supreme Court, 28 Jan 2022. That is before 1 Feb 2022, so the six-month filing limit applies.' },
    ],
    audit: [
      { id: 'ev_4', at: '2026-12-13T15:12:00+05:30', event: 'Counsel kept Article 6', detail: '“Charged on 5 Mar 2021”', built_with: 'Human decision', built_with_detail: null, sources: ['echr:6', 'case:2290'], by: 'A. Novak' },
      { id: 'ev_3', at: '2026-12-13T15:10:00+05:30', event: 'Article 5 verified', detail: null, built_with: 'Human decision', built_with_detail: null, sources: ['echr:5', 'case:4211', 'case:917'], by: 'A. Novak' },
      { id: 'ev_2', at: '2026-12-13T14:02:00+05:30', event: 'Analysis 03', detail: 'Art. 5 and 10 likely, Art. 6 review', built_with: MODEL, built_with_detail: 'graph 13 Dec 2026 · prompt v1', sources: ['echr:5', 'echr:10', 'echr:6', 'case:4211', 'case:917', 'case:30', 'case:2290'], by: 'Stare' },
      { id: 'ev_1', at: '2026-12-10T11:47:00+05:30', event: 'Analysis 02', detail: 'Art. 5 likely, Art. 6 review', built_with: MODEL, built_with_detail: 'graph 10 Dec 2026 · prompt v1', sources: ['echr:5', 'echr:6', 'case:4211', 'case:2290'], by: 'Stare' },
    ],
  },
  bare({ id: 'okafor', title: 'Okafor v. [Respondent State]', relevant_date: '2020-09-17', opened: '2021-11-04', assignee: 'R. Mehta', status: 'Filed', next_hearing: '2027-01-22', law_changes: 1, open_reviews: 1 }, 'The applicant was detained pending deportation for eleven months and says the conditions of detention were inhuman.'),
  bare({ id: 'kaya', title: 'Kaya v. [Respondent State]', relevant_date: '2019-11-25', opened: '2021-03-02', assignee: 'R. Mehta', status: 'Filed', next_hearing: '2027-02-09', law_changes: 2 }, 'The applicant’s home and office were searched and his files seized without a judge’s order.'),
  bare({ id: 'marchetti', title: 'Marchetti v. [Respondent State]', relevant_date: '2022-06-09', opened: '2022-08-30', assignee: 'L. Dubois', status: 'Awaiting judgment' }, 'Civil proceedings over the applicant’s property have been pending for twelve years.'),
  bare({ id: 'press-union', title: 'Press union data retention', relevant_date: '2023-02-01', opened: '2023-03-14', assignee: 'A. Novak', status: 'Drafting application' }, 'A journalists’ union challenges a law requiring providers to keep communications data for two years.'),
  bare({ id: 'rao', title: 'Rao custody matter', relevant_date: '2024-08-05', opened: '2024-08-19', assignee: 'L. Dubois', status: 'Intake', next_hearing: '2026-12-16', forum: 'Domestic', pack: 'in-bns' }, 'A dispute over interim custody, opened under the preview pack.'),
  bare({ id: 'petrova', title: 'Petrova v. [Respondent State]', relevant_date: '2023-04-12', opened: '2023-07-07', assignee: 'A. Novak', status: 'Intake', open_reviews: 1 }, 'The applicant was refused registration of a religious association.'),
  bare({ id: 'hosseini', title: 'Hosseini v. [Respondent State]', relevant_date: '2022-01-30', opened: '2022-10-11', assignee: 'R. Mehta', status: 'Awaiting judgment' }, 'The applicant was held incommunicado for five days after a demonstration.'),
]

function findMatter(id: string): MatterDetail {
  return matters.find((m) => m.id === id) ?? fail('not_found', 'No such matter.')
}

function toSummary(matter: MatterDetail): MatterSummary {
  const copy: Partial<MatterDetail> = { ...matter }
  delete copy.facts
  delete copy.analyses
  delete copy.notes
  delete copy.audit
  return copy as MatterSummary
}

function stats(): MatterStats {
  const limit = new Date(Date.parse(TODAY) + 60 * 86_400_000).toISOString().slice(0, 10)
  return {
    open: matters.length,
    with_law_changes: matters.filter((m) => m.law_changes > 0).length,
    awaiting_review: matters.filter((m) => m.open_reviews > 0).length,
    hearings_60d: matters.filter((m) => m.next_hearing && m.next_hearing >= TODAY && m.next_hearing <= limit).length,
  }
}

// ---------- benchmark: development results ----------

const BENCHMARK: BenchmarkResponse = {
  split: 'dev',
  cases: 150,
  model: MODEL,
  test_status: 'pending',
  test_cases_planned: 300,
  boards: [
    {
      task: 'B',
      scores: [
        { system: 'graph', name: 'Stare graph', detail: 'vector RAG + graph evidence', micro: 84.3, macro: 78.4 },
        { system: 'rag', name: 'Vector RAG', detail: '5 similar cases + Convention text', micro: 86.4, macro: 80.7 },
        { system: 'llm_only', name: 'Model only', detail: 'no retrieval', micro: 83.4, macro: 88.6 },
      ],
      comparisons: [
        { against: 'rag', delta_micro: -2.1, ci_micro: [-4.1, -0.2], p_micro: 0.981, delta_macro: -2.3, ci_macro: [-5.0, -0.3], p_macro: 0.992 },
      ],
    },
    {
      task: 'A',
      scores: [
        { system: 'graph', name: 'Stare graph', detail: 'vector RAG + graph evidence', micro: 75.3, macro: 68.0 },
        { system: 'rag', name: 'Vector RAG', detail: '5 similar cases + Convention text', micro: 75.6, macro: 69.1 },
        { system: 'llm_only', name: 'Model only', detail: 'no retrieval', micro: 73.0, macro: 63.3 },
      ],
      comparisons: [
        { against: 'rag', delta_micro: -0.3, ci_micro: [-3.7, 3.5], p_micro: 0.555, delta_macro: -1.1, ci_macro: [-4.8, 2.4], p_macro: 0.711 },
        // dev.md has no paired test for graph against model only: these are the score differences.
        { against: 'llm_only', delta_micro: 2.3, ci_micro: null, p_micro: null, delta_macro: 4.7, ci_macro: null, p_macro: null },
      ],
    },
  ],
  explorer: [
    {
      id: 387,
      title: 'Injuries in police custody',
      summary: 'Both systems match the Court',
      facts_excerpt: 'At around 10 p.m. on 6 October 2006 the applicant was arrested on the street. He was handcuffed and taken to the police station … According to Ms P. and two other female witnesses, the applicant had no injuries before his arrest …',
      gold: ['3', '5'],
      graph: ['3', '5'],
      rag: ['3', '5'],
      candidates: [
        { article: '3', lift: 5.173, line: '50 of 50 similar cases alleged it (100% vs 19% of all cases, lift 5.2×)' },
        { article: '5', lift: 1.083, line: '8 of 50 similar cases (20% vs 18%, lift 1.1×); facts mention “liberty”' },
        { article: '6', lift: 0.382, line: '12 of 50 similar cases (23% vs 60%, lift 0.4×)' },
      ],
      verdict: 'Both answers are exactly the Court’s. Article 5 is only about as common as usual among the neighbours, but the facts carry it. An earlier version of the graph, which replaced vector RAG’s context instead of adding to it, missed it.',
    },
    {
      id: 367,
      title: 'A father’s contact with his son',
      summary: 'Graph right, vector RAG adds Article 6',
      facts_excerpt: 'The applicant’s son, D., was born on 18 July 1998. The applicant and D.’s mother, Ms K., separated in 1999 … Since 1999, the parents have been in dispute over contact and custody …',
      gold: ['8'],
      graph: ['8'],
      rag: ['6', '8'],
      candidates: [
        { article: '6', lift: 0.959, line: '25 of 50 similar cases alleged it (58% vs 60% of all cases, lift 1.0×)' },
        { article: '8', lift: 6.602, line: '44 of 50 similar cases (77% vs 12%, lift 6.6×)' },
        { article: '10', lift: 1.065, line: '1 of 50 similar cases (5% vs 5%, lift 1.1×)' },
      ],
      verdict: 'Vector RAG copied Article 6 from its neighbours, as it often does: Article 6 is alleged in 60% of all cases. The graph’s numbers say it is no more common here than anywhere, and the model left it out.',
    },
    {
      id: 6,
      title: 'Opposition activists detained',
      summary: 'Graph adds Article 8',
      facts_excerpt: 'At the material time the applicants were members of the main opposition parties or groups in the country … The year 2011 was marked by an increased number of opposition demonstrations …',
      gold: ['5', '6', '11'],
      graph: ['5', '6', '8', '11'],
      rag: ['5', '6', '11'],
      candidates: [
        { article: '5', lift: 5.008, line: '22 of 50 similar cases alleged it (90% vs 18% of all cases, lift 5.0×)' },
        { article: '6', lift: 1.558, line: '30 of 50 similar cases (94% vs 60%, lift 1.6×); facts mention “legal assistance”' },
        { article: '8', lift: 0.139, line: '3 of 50 similar cases (2% vs 12%, lift 0.1×); facts mention “home”' },
        { article: '11', lift: 48.189, line: '17 of 50 similar cases (87% vs 2%, lift 48.2×); facts mention “police”' },
        { article: 'P1-1', lift: 0.057, line: '1 of 50 similar cases (1% vs 17%, lift 0.1×)' },
      ],
      verdict: 'The graph’s main failure. Its own numbers say Article 8 is far less common than usual here, yet naming it was enough for the model to add it. This is why the graph still trails vector RAG on articles alleged.',
    },
  ],
  asof: {
    status: 'done',
    questions_total: 33,
    model: 'Gemini 3.1 Flash-Lite',
    graph_correct: 33,
    rag_correct: 21,
    examples: [
      {
        id: 'significant-disadvantage@2010-05-31',
        date: '2010-05-31',
        question: 'An application is examined for admissibility on 31 May 2010. Does Article 35 § 3 of the Convention, as in force on that date, allow the Court to declare it inadmissible because the applicant has not suffered a significant disadvantage?',
        answer: 'No',
        unit: 'not yet',
        source: 'Article 35 § 3(b) was added by Protocol No. 14, in force from 1 June 2010.',
        graph_correct: true,
        rag_correct: false,
      },
      {
        id: 'filing-limit@2021-08-01',
        date: '2021-08-01',
        question: 'The final domestic decision in the applicant’s case was taken on 1 August 2021. Under Article 35 § 1 of the Convention, within what period from that decision must the application be lodged with the Court?',
        answer: '6',
        unit: 'months',
        source: 'Protocol No. 15 is in force from this day, but its four-month limit applies only to final decisions from 1 February 2022.',
        graph_correct: true,
        rag_correct: false,
      },
      {
        id: 'filing-limit@2022-02-01',
        date: '2022-02-01',
        question: 'The final domestic decision in the applicant’s case was taken on 1 February 2022. Under Article 35 § 1 of the Convention, within what period from that decision must the application be lodged with the Court?',
        answer: '4',
        unit: 'months',
        source: 'Protocol No. 15, Article 4, amending Article 35 § 1; applies to final decisions from 1 February 2022.',
        graph_correct: true,
        rag_correct: true,
      },
    ],
  },
  ablation: {
    cases: 1000,
    axis_min: 70,
    axis_max: 78,
    delta_micro: 2.2,
    p_micro: 0.001,
    held_out_delta_micro: -0.4,
    held_out_cases: 200,
    steps: [
      { name: 'Nearest-case voting', detail: '10 most similar cases vote', micro: 73.5, role: 'step' },
      { name: 'Graph: precedent only', detail: '50 similar cases, weighted', micro: 74.7, role: 'step' },
      { name: '+ base-rate correction', detail: 'discount articles common everywhere', micro: 75.5, role: 'step' },
      { name: '+ legal concepts', detail: 'the scoring in use', micro: 75.8, role: 'frozen' },
      { name: '+ co-allegation edges', detail: 'tried, left out', micro: 74.9, role: 'dropped' },
      { name: '+ Article 14 hold-back', detail: 'tried, left out', micro: 75.6, role: 'dropped' },
    ],
  },
  efficiency: {
    tokens: { graph: 3970, rag: 3760 },
    retrieval_p50_s: { graph: 1.1, rag: 0.78 },
    cost_per_1k_usd: { graph: 1.39, rag: 1.31 },
    graph_build_usd: 0.024,
    graph_rebuild_minutes: 3.5,
  },
  published: [
    { system: 'Legal-BERT, fine-tuned', source: 'LexGLUE paper', micro: 80.4, macro: 74.7 },
    { system: 'TF-IDF and SVM', source: 'LexGLUE paper', micro: 73.0, macro: 63.8 },
    { system: 'ChatGPT, zero-shot', source: 'arXiv 2304.12202', micro: 62.8, macro: 55.3 },
    { system: 'Random', source: 'LexGLUE paper', micro: 15.0, macro: 12.5 },
  ],
  graph_snapshot: SNAPSHOT,
}

// ---------- the API ----------

/** The first health check starts a short pretend cold start, so the waking screen can be seen. */
let readyAt: number | null = null
let runCount = 3
const runs = new Map<string, AnalyzeRequest>(
  ['run_ilyin_03', 'run_ilyin_02'].map((id) => [id, { facts: SAMPLE_FACTS, date: SAMPLE_DATE, pack: 'echr' }]),
)

export const mockApi: Api = {
  async health() {
    readyAt ??= Date.now() + 4500
    await sleep(120)
    const ready = Date.now() >= readyAt
    return {
      status: ready ? 'ready' : 'waking',
      graph_snapshot: ready ? SNAPSHOT.date : null,
      nodes: ready ? SNAPSHOT.nodes : null,
      edges: ready ? SNAPSHOT.edges : null,
    }
  },

  async analyze(request, signal) {
    await sleep(request.mode === 'graph_only' ? 900 : 3700, signal)
    if (request.pack !== 'echr') fail('pack_unavailable', 'The India preview pack is not available in this demo yet.')
    if (!request.facts.trim()) fail('bad_request', 'The facts are empty.')
    const runId = `run_demo_${String(++runCount).padStart(2, '0')}`
    runs.set(runId, request)
    return clone(analysis(request, runId))
  },

  async getAnalysis(runId) {
    await sleep(150)
    const request = runs.get(runId) ?? fail('not_found', 'No saved analysis with this id.')
    return clone(analysis(request, runId))
  },

  async verify(runId, request) {
    await sleep(150)
    const provision = provisions(SAMPLE_DATE).find((p) => p.id === request.provision_id) ?? fail('not_found', 'No such provision.')
    const verb = {
      verified: `Article ${provision.id} verified`,
      kept: `Counsel kept Article ${provision.id}`,
      removed: `Counsel removed Article ${provision.id}`,
    }
    const event: AuditEvent = {
      id: `ev_${Date.now()}`,
      at: NOW,
      event: verb[request.decision],
      detail: request.reason ? `“${request.reason}”` : null,
      built_with: 'Human decision',
      built_with_detail: null,
      sources: provision.sources.map((s) => s.id),
      by: request.by,
    }
    matters.find((m) => m.analyses.some((a) => a.run_id === runId))?.audit.unshift(event)
    return clone(event)
  },

  async listMatters() {
    await sleep(120)
    return { matters: matters.map(toSummary), stats: stats() }
  },

  async createMatter(input) {
    await sleep(200)
    const detail: MatterDetail = {
      ...summary({ id: `matter-${matters.length + 1}`, title: input.title, relevant_date: input.relevant_date, opened: TODAY, assignee: 'A. Novak', status: 'Intake', pack: input.pack, facts_excerpt: input.facts.slice(0, 200) }),
      facts: input.facts,
      analyses: input.run_id
        ? [{ run_id: input.run_id, number: 1, created_at: NOW, superseded: false, chips: [{ label: 'Art. 5 likely', tone: 'ok' }, { label: 'Art. 10 likely', tone: 'ok' }, { label: 'Art. 6 review', tone: 'warn' }] }]
        : [],
      notes: [],
      audit: [],
    }
    matters.unshift(detail)
    return clone(detail)
  },

  async getMatter(id) {
    await sleep(120)
    return clone(findMatter(id))
  },

  async updateMatter(id, patch) {
    await sleep(150)
    return clone(Object.assign(findMatter(id), patch))
  },

  async addNote(id, note) {
    await sleep(120)
    const saved = { id: `note_${Date.now()}`, at: NOW, ...note }
    findMatter(id).notes.push(saved)
    return clone(saved)
  },

  async lawWatch(id) {
    await sleep(120)
    const matter = findMatter(id)
    const texts = ['For final decisions from this date.', 'Adds subsidiarity and the margin of appreciation.', null]
    const changes: LawChange[] = CHANGE_LOG.map((c, i) => ({ ...c, affects: false, text: texts[i] }))
    if (id === 'ilyin') {
      changes[0] = { ...changes[0], affects: true, text: 'For final decisions from this date. Here the final decision was 28 Jan 2022, so six months still applies.' }
    }
    return clone({
      since_opened: changes.filter((c) => c.date > matter.opened),
      earlier: changes.filter((c) => c.date <= matter.opened),
    })
  },

  async benchmark() {
    await sleep(80)
    return clone(BENCHMARK)
  },
}
