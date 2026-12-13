import { useState, type CSSProperties } from 'react'
import { api } from '../api'
import type { AsofTrack, BenchmarkResponse, ExplorerCase, SystemId, Task, TaskBoard } from '../api/types'
import { Footer, Header, REPO_URL } from '../components/chrome'
import { CountUp, LoadError, Loading, Reveal, Seg } from '../components/ui'
import { cx, day, signed } from '../lib/format'
import { useAsync, useInView, useTitle, useTypewriter } from '../lib/hooks'

export default function Benchmark() {
  useTitle('Benchmark · Stare')
  const { data, error, reload } = useAsync(() => api.benchmark(), 'benchmark')
  return (
    <div className="pg-benchmark">
      <Header variant="site" />
      <main id="main">
        {error && (
          <div className="wrap" style={{ paddingBlock: 64 }}>
            <LoadError error={error} retry={reload} />
          </div>
        )}
        {!data && !error && (
          <div className="wrap" style={{ minHeight: '70vh' }}>
            <Loading what="the benchmark" />
          </div>
        )}
        {data && <Sections data={data} />}
      </main>
      <Footer />
    </div>
  )
}

function Sections({ data }: { data: BenchmarkResponse }) {
  return (
    <>
      <Hero data={data} />
      <Explorer cases={data.explorer} />
      <AsOf track={data.asof} />
      <Ablation data={data} />
      <Costs data={data} />
      <Published data={data} />
      <Reproduce />
    </>
  )
}

// ---------- scoreboard ----------

const NAMES: Record<SystemId, string> = { graph: 'Stare graph', rag: 'vector RAG', llm_only: 'model only' }

const range = ([low, high]: [number, number]) => (
  <b>
    {signed(low)} to {signed(high)}
  </b>
)

const pValue = (p: number | null) => (p === null ? null : ` (p = ${p.toFixed(2)})`)

/** One plain sentence about the graph against vector RAG, and one that qualifies it. */
function Delta({ board }: { board: TaskBoard }) {
  const rag = board.comparisons.find((c) => c.against === 'rag')
  const alone = board.comparisons.find((c) => c.against === 'llm_only')
  if (!rag) return null
  const tie = rag.ci_micro ? rag.ci_micro[0] <= 0 && rag.ci_micro[1] >= 0 : rag.delta_micro === 0
  const macroClear = rag.ci_macro ? rag.ci_macro[0] > 0 || rag.ci_macro[1] < 0 : true
  return (
    <div className="delta">
      <span className={cx('pill', tie ? 'pill--tie' : 'pill--down')}>
        {tie ? 'A tie with vector RAG' : `Graph ${Math.abs(rag.delta_micro).toFixed(1)} points ${rag.delta_micro < 0 ? 'below' : 'above'} ${NAMES.rag}`}
      </span>
      {tie && alone ? (
        <span>
          Graph against model only: <b>{signed(alone.delta_micro)}</b> micro{pValue(alone.p_micro)}, <b>{signed(alone.delta_macro)}</b> macro{pValue(alone.p_macro)}
        </span>
      ) : (
        rag.ci_micro && (
          <span>
            95% CI {range(rag.ci_micro)} · macro-F1 <b>{signed(rag.delta_macro)}</b> for the graph{macroClear ? '' : ' (not significant)'}
          </span>
        )
      )}
    </div>
  )
}

function Hero({ data }: { data: BenchmarkResponse }) {
  const [task, setTask] = useState<Task>('B')
  const board = data.boards.find((b) => b.task === task)!
  const heldOut = data.split === 'dev'
  const cases = `${data.cases} ${heldOut ? 'held-out development' : 'frozen test'} cases`
  return (
    <section className="on-green ruled-green">
      <div className="wrap b-hero">
        <div className="sec-head" style={{ margin: 0, maxWidth: 820 }}>
          <Reveal as="span" className="kicker">
            Benchmark · LexGLUE ECtHR
          </Reveal>
          <Reveal as="h1" className="h1 b-title" d={1}>
            Graph vs vector RAG, <span className="hl">measured in the open.</span>
          </Reveal>
          <Reveal as="p" className="lead" d={2}>
            Which articles of the Convention does a case raise? Three systems answered for the same {data.cases} {heldOut ? 'held-out' : 'frozen'} European Court cases, with the same model and the same budget for the facts. Here is how they did, including where the graph lost.
          </Reveal>
        </div>
        <Reveal className="board" d={2}>
          <div className="board__top">
            <Seg label="Task" options={[{ value: 'B', label: 'Articles alleged' }, { value: 'A', label: 'Violations found' }]} value={task} onChange={setTask} />
            <span>
              Micro-F1 · {cases} · {data.model}
            </span>
          </div>
          <div className="scores">
            {board.scores.map((s) => (
              <div key={`${task}-${s.system}`} className={cx('score', s.system === 'graph' && 'score--us')}>
                <span>
                  <strong>{s.name}</strong>
                  {s.detail}
                </span>
                <CountUp as="b" className="num" to={s.micro} decimals={1} duration={1100} />
              </div>
            ))}
          </div>
          <Delta board={board} />
        </Reveal>
        {data.test_status === 'pending' && (
          <Reveal as="p" className="small">
            Development results. The final test on {data.test_cases_planned} frozen cases is pending: it runs once per system, and its numbers will replace these whatever they are.
          </Reveal>
        )}
      </div>
    </section>
  )
}

// ---------- case explorer ----------

type LabelKind = 'gold' | 'ok' | 'fp' | 'fn'
const KIND_WORDS: Record<LabelKind, string> = { gold: '', ok: ', right', fp: ', wrongly added', fn: ', missed' }

function Lab({ article, kind }: { article: string; kind: LabelKind }) {
  return (
    <span className={`lab lab--${kind}`}>
      {article === 'P1-1' ? 'P1-1' : `Art. ${article}`}
      <span className="sr">{KIND_WORDS[kind]}</span>
    </span>
  )
}

const judged = (predicted: string[], gold: string[]) => (
  <>
    {predicted.map((a) => (
      <Lab key={a} article={a} kind={gold.includes(a) ? 'ok' : 'fp'} />
    ))}
    {gold
      .filter((a) => !predicted.includes(a))
      .map((a) => (
        <Lab key={a} article={a} kind="fn" />
      ))}
  </>
)

/** The lift bands of `liftWords`, short enough for a column. */
function reading(lift: number): { word: string; colour: string } {
  if (lift >= 1.2) return { word: 'above usual', colour: 'var(--color-green)' }
  if (lift >= 0.8) return { word: 'about usual', colour: 'var(--color-ink-2)' }
  return { word: 'below usual', colour: 'var(--color-warn)' }
}

function Explorer({ cases }: { cases: ExplorerCase[] }) {
  const [index, setIndex] = useState(0)
  const c = cases[index]
  if (!c) return null
  return (
    <section className="sec">
      <div className="wrap">
        <div className="sec-head">
          <Reveal as="h2" className="h2">
            Three real cases, <em className="i">side by side.</em>
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            From the development set. One where both systems are right, one where the graph is right and vector RAG is not, and one where the graph is wrong.
          </Reveal>
        </div>
        <Reveal className="cx" d={1}>
          <div className="cx__tabs" role="tablist" aria-label="Cases">
            {cases.map((item, i) => (
              <button key={item.id} type="button" className="ctab" role="tab" aria-selected={i === index} onClick={() => setIndex(i)}>
                <b>{item.title}</b>
                <span>
                  Case {item.id} · {item.summary}
                </span>
              </button>
            ))}
          </div>
          <div className="cpanel" role="tabpanel">
            <p className="cfacts">
              <small>Facts, LexGLUE development case {c.id} (excerpt)</small>
              {c.facts_excerpt}
            </p>
            <div>
              <div className="crow">
                <span>
                  Court’s answer<small>gold labels</small>
                </span>
                <div className="labs">
                  {c.gold.map((a) => (
                    <Lab key={a} article={a} kind="gold" />
                  ))}
                </div>
              </div>
              <div className="crow">
                <span>Stare graph</span>
                <div className="labs">{judged(c.graph, c.gold)}</div>
              </div>
              <div className="crow">
                <span>Vector RAG</span>
                <div className="labs">{judged(c.rag, c.gold)}</div>
              </div>
            </div>
            <div className="key" aria-hidden="true">
              <span><span className="lab lab--ok">Art. 5</span> right</span>
              <span><span className="lab lab--fp">Art. 6</span> wrongly added</span>
              <span><span className="lab lab--fn">Art. 5</span> missed</span>
            </div>
            <div className="cands">
              <span className="small">What the graph put in front of the model</span>
              {c.candidates.map((cand) => (
                <div key={cand.article} className="cand">
                  <b>{cand.article === 'P1-1' ? 'P1-1' : `Art. ${cand.article}`}</b>
                  <i style={{ color: reading(cand.lift).colour }}>{reading(cand.lift).word}</i>
                  <em>{cand.line}</em>
                </div>
              ))}
            </div>
            <p className="verdict">{c.verdict}</p>
          </div>
        </Reveal>
      </div>
    </section>
  )
}

// ---------- as-of track ----------

/** Broken axis: 2008 to 2020 compressed into the left part, 2021 onwards expanded. */
function position(date: string): number {
  const [y, m, d] = date.split('-').map(Number)
  const year = y + (m - 1) / 12 + (d - 1) / 365
  return year < 2021 ? (year - 2008) * 3.4625 : 50 + (year - 2021) * 33.3
}

const EVENTS = [
  { date: '2010-06-01', label: 'Protocol 14' },
  { date: '2021-08-01', label: 'Protocol 15' },
  { date: '2022-02-01', label: '4-month limit' },
]

const YEARS = [2008, 2012, 2016, 2020, 2021, 2022]

function Result({ correct }: { correct: boolean | null }) {
  if (correct === null) return <span className="pend">result pending</span>
  return <b className={cx('res-mark', correct ? 'right' : 'wrong')}>{correct ? 'Right' : 'Wrong'}</b>
}

function AsOf({ track }: { track: AsofTrack }) {
  const [index, setIndex] = useState(1)
  const q = track.examples[index] ?? track.examples[0]
  const total = track.questions_total
  const scores = [
    { name: 'Stare graph, law as of the date', value: track.graph_correct, us: true },
    { name: 'Vector RAG, retrieved text', value: track.rag_correct, us: false },
  ]
  return (
    <section className="sec" id="as-of" style={{ paddingTop: 0 }}>
      <div className="wrap">
        <div className="sec-head">
          <Reveal as="h2" className="h2">
            When the date <span className="hl">changes the answer.</span>
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            A second, smaller track we built ourselves: {total} questions about the Convention’s own history, each tied to a date and an official source. Same model, prompt and documents for both systems; only the context differs. The graph reads the rule in force on the question’s date, while vector RAG retrieves passages of text.
          </Reveal>
        </div>
        <Reveal className="asof" d={1}>
          <div className="track" role="group" aria-label="Timeline of Convention changes with example questions">
            <div className="track__line" style={{ left: 0, width: '46%' }} />
            <div className="track__line" style={{ left: '49%', right: 0 }} />
            <span className="track__brk" aria-hidden="true" />
            {YEARS.map((year) => (
              <span key={year} className="track__yr" style={{ left: `${position(`${year}-01-01`)}%` }}>
                {year}
              </span>
            ))}
            {EVENTS.map((e) => (
              <div key={e.label} className="track__ev" style={{ left: `${position(e.date)}%` }}>
                <i />
                <span>{e.label}</span>
              </div>
            ))}
            {track.examples.map((x, i) => (
              <button key={x.id} type="button" className="track__q" style={{ left: `${position(x.date)}%` }} aria-pressed={i === index} aria-label={`Question ${i + 1}, as of ${day(x.date)}`} onClick={() => setIndex(i)}>
                <b>Q{i + 1}</b>
              </button>
            ))}
          </div>
          {q && (
            <div className="qcard" aria-live="polite">
              <span className="small">
                Example {index + 1} · as of {day(q.date)}
              </span>
              <q>{q.question}</q>
              <div className="qa-row">
                <div className="ans">
                  <span className="lbl">Correct answer</span>
                  <span>
                    <b>{q.answer}</b> {q.unit}
                  </span>
                </div>
                <div>
                  <span className="lbl">Stare graph</span>
                  <Result correct={q.graph_correct} />
                </div>
                <div>
                  <span className="lbl">Vector RAG</span>
                  <Result correct={q.rag_correct} />
                </div>
              </div>
              <p className="qsrc">Source: {q.source}</p>
            </div>
          )}
          <div className="asof-score">
            {scores.map((s) => (
              <div key={s.name}>
                <span className="small">{s.name}</span>
                <b className={cx(s.value !== null && (s.us ? 'us' : 'them'))}>
                  {s.value ?? '––'} / {total}
                </b>
                <span className="small">{s.value === null ? 'pending' : `${track.model}, the same for both`}</span>
              </div>
            ))}
          </div>
          <p className="small">
            Self-made and supplementary, not an official benchmark: the graph’s dated rules were written from the same clauses as the questions. The <a href={`${REPO_URL}/tree/main/bench`}>question file</a>, with each answer’s source, is in the repository.
          </p>
        </Reveal>
      </div>
    </section>
  )
}

// ---------- ablation ----------

function Ablation({ data }: { data: BenchmarkResponse }) {
  const { ablation } = data
  const [ref, seen] = useInView<HTMLDivElement>()
  const span = ablation.axis_max - ablation.axis_min
  const ticks = Array.from({ length: 5 }, (_, i) => ablation.axis_min + (span * i) / 4)
  return (
    <section className="sec on-green ruled-green">
      <div className="wrap">
        <div className="sec-head">
          <Reveal as="h2" className="h2">
            What each part of the graph adds.
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            With no language model at all, on all {ablation.cases.toLocaleString('en-GB')} development cases. Each step adds one idea; the two faded rows were tried and left out. Micro-F1, articles alleged.
          </Reveal>
        </div>
        <div ref={ref} className={cx('ladder', seen && 'is-in')}>
          {ablation.steps.map((s) => (
            <div key={s.name} className={cx('rung', s.role === 'frozen' && 'rung--us', s.role === 'dropped' && 'rung--off')}>
              <div className="rung__n">
                {s.name}
                <small>{s.detail}</small>
              </div>
              <div className="rung__t">
                <div className="rung__f" style={{ '--w': `${(((s.micro - ablation.axis_min) / span) * 100).toFixed(1)}%` } as CSSProperties} />
              </div>
              <CountUp as="div" className="rung__v num" to={s.micro} decimals={1} />
            </div>
          ))}
        </div>
        <div className="axis" style={{ marginTop: 12 }} aria-hidden="true">
          <span />
          <div>
            {ticks.map((t) => (
              <i key={t} style={{ fontStyle: 'normal' }}>
                {t}
              </i>
            ))}
          </div>
          <i />
        </div>
        <p className="small" style={{ marginTop: 20 }}>
          The axis starts at {ablation.axis_min} so the differences are visible. Graph against nearest-case voting: {signed(ablation.delta_micro)} points, p = {ablation.p_micro}. Most of these cases also chose the graph’s settings; on the {ablation.held_out_cases} that did not, the difference is {signed(ablation.held_out_delta_micro)} (not significant).
        </p>
      </div>
    </section>
  )
}

// ---------- cost and speed ----------

function Costs({ data }: { data: BenchmarkResponse }) {
  const e = data.efficiency
  const tiles = [
    { label: 'Tokens per question', value: e.tokens.graph, decimals: 0, note: `vector RAG ${e.tokens.rag.toLocaleString('en-GB')}` },
    { label: 'Retrieval time, median', value: e.retrieval_p50_s.graph, decimals: 2, suffix: ' s', note: `vector RAG ${e.retrieval_p50_s.rag.toFixed(2)} s` },
    { label: 'Cost per 1,000 questions', value: e.cost_per_1k_usd.graph, decimals: 2, prefix: '$', note: `vector RAG $${e.cost_per_1k_usd.rag.toFixed(2)}, at the paid price` },
    { label: 'Building the graph, once', value: e.graph_build_usd, decimals: 3, prefix: '$', note: `${data.graph_snapshot.nodes.toLocaleString('en-GB')} nodes · about ${e.graph_rebuild_minutes} min to rebuild` },
  ]
  return (
    <section className="sec">
      <div className="wrap">
        <div className="sec-head">
          <Reveal as="h2" className="h2">
            What the graph costs per question.
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            The graph adds a short evidence block to vector RAG’s context. It costs a little more and takes a little longer.
          </Reveal>
        </div>
        <div className="tiles">
          {tiles.map((t, i) => (
            <Reveal key={t.label} className="tile" d={i || undefined}>
              <span className="small">{t.label}</span>
              <CountUp as="b" to={t.value} decimals={t.decimals} prefix={t.prefix} suffix={t.suffix} />
              <span className="vs">{t.note}</span>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  )
}

// ---------- published results and fairness ----------

function Published({ data }: { data: BenchmarkResponse }) {
  return (
    <section className="sec" style={{ paddingTop: 0 }}>
      <div className="wrap two">
        <div>
          <div className="sec-head" style={{ marginBottom: 28 }}>
            <Reveal as="h2" className="h2">
              Published results
            </Reveal>
            <Reveal as="p" className="body" d={1}>
              For context only: these used the full 1,000-case test set and other setups, so they are <b>not directly comparable</b>.
            </Reveal>
          </div>
          <Reveal className="tbox">
            <table className="t">
              <thead>
                <tr>
                  <th scope="col" style={{ width: '60%' }}>System</th>
                  <th scope="col" className="r" style={{ width: '20%' }}>Micro-F1</th>
                  <th scope="col" className="r" style={{ width: '20%' }}>Macro-F1</th>
                </tr>
              </thead>
              <tbody>
                {data.published.map((p) => (
                  <tr key={p.system}>
                    <th scope="row" style={{ fontWeight: 500 }}>
                      {p.system}
                      <small>{p.source}</small>
                    </th>
                    <td className="r">{p.micro.toFixed(1)}</td>
                    <td className="r">{p.macro.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Reveal>
        </div>
        <div>
          <div className="sec-head" style={{ marginBottom: 28 }}>
            <Reveal as="h2" className="h2">
              How we kept it fair
            </Reveal>
          </div>
          <Reveal as="ol" className="tline">
            <li className="on">
              <b>Froze the test set first</b>
              <p>{data.test_cases_planned} case ids drawn at random (seed 42) before any system existed.</p>
            </li>
            <li className="on">
              <b>Tuned on development data only</b>
              <p>Every choice, from retrieval depth to the prompt, was made on development cases.</p>
            </li>
            <li className={data.test_status === 'done' ? 'on' : undefined}>
              <b>Ran each final system once</b>
              <p>Same pinned model, same 16,000-character budget for the facts, both tasks, micro and macro F1.</p>
            </li>
            <li>
              <b>Published every run</b>
              <p>Including the ones that lost. If the free quota runs short, we report the largest prefix every system finished, and say so.</p>
            </li>
          </Reveal>
        </div>
      </div>
    </section>
  )
}

// ---------- reproduce ----------

const COMMANDS = [`git clone ${REPO_URL}`, 'cd stare', 'make setup', 'make up', 'make index', 'make graph', 'make eval']
const COMMENT = 'replays cached answers, no key needed'
const SCRIPT = `${COMMANDS.join('\n')}\n${COMMENT}`

/** The commands type themselves out, one line after another. */
function Terminal() {
  const [ref, seen] = useInView<HTMLPreElement>(20)
  const typed = useTypewriter(SCRIPT, seen, 140).split('\n')
  return (
    <pre ref={ref} aria-label="Commands to reproduce the benchmark">
      {typed.map((line, i) =>
        i < COMMANDS.length ? (
          <div key={i}>
            <span className="p">$ </span>
            {line}
          </div>
        ) : (
          <div key={i} className="c">
            # {line}
          </div>
        ),
      )}
      {typed.length > COMMANDS.length && typed[COMMANDS.length] === COMMENT && (
        <div>
          <span className="p">$ </span>
          <span className="caret" />
        </div>
      )}
    </pre>
  )
}

function Reproduce() {
  const [label, setLabel] = useState('Copy')
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(COMMANDS.join('\n'))
      setLabel('Copied')
    } catch {
      setLabel('Select and copy')
    }
    setTimeout(() => setLabel('Copy'), 1600)
  }
  return (
    <section className="sec" id="reproduce" style={{ paddingTop: 0 }}>
      <div className="wrap two" style={{ alignItems: 'center' }}>
        <div className="sec-head" style={{ margin: 0 }}>
          <Reveal as="h2" className="h2">
            Reproduce it in five commands.
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            Every model answer is cached in the repository, so the tables rebuild with no API key and match these numbers exactly. Docker runs the graph database.
          </Reveal>
        </div>
        <Reveal className="term" d={1}>
          <div className="term__bar">
            <span>terminal</span>
            <button type="button" onClick={() => void copy()}>
              {label}
            </button>
          </div>
          <Terminal />
        </Reveal>
      </div>
    </section>
  )
}
