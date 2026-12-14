import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { SAMPLE_FACTS } from '../api/sample'
import type { GraphPath, Task } from '../api/types'
import { ArrowIcon, Brand, PixelIcon, type PixelName } from '../components/art'
import { Footer, Header, REPO_URL } from '../components/chrome'
import { PathDiagram } from '../components/PathDiagram'
import { Badge, CountUp, Reveal, Seg } from '../components/ui'
import { cx } from '../lib/format'
import { useAsync, useInView, useMediaQuery, useReducedMotion, useTitle, useTypewriter } from '../lib/hooks'

/** The illustrative diagram of the hero and the "how it works" stage. */
function miniPaths(withCites: boolean, precedent: string): GraphPath[] {
  return [
    { id: 'concept', label: '“pre-trial detention”', caption: 'Concept', cites: withCites ? [1] : [] },
    { id: 'precedent', label: precedent, caption: 'Precedent', cites: withCites ? [2] : [] },
  ].map((mid) => ({
    nodes: [
      { id: 'facts', kind: 'facts', label: 'Facts', caption: null, cites: [], weak: false },
      { ...mid, kind: mid.id as 'concept' | 'precedent', weak: false },
      { id: 'article', kind: 'article', label: 'Art. 5', caption: 'strong', cites: [], weak: false },
    ],
    edges: [
      { from: 'facts', to: mid.id, label: null, weak: false },
      { from: mid.id, to: 'article', label: null, weak: false },
    ],
  }))
}

// The counts and quotes on this page are from the recorded analysis of the sample matter.
const DEMO_PATHS = miniPaths(true, '40 of 50 similar cases')
const HOW_PATHS = miniPaths(false, '40 of 50 cases')
/** The hero and the steps tell the matter without its last sentence, as the design does. */
const LANDING_FACTS = SAMPLE_FACTS.slice(0, SAMPLE_FACTS.indexOf(' During detention'))
const DEMO_FACTS = `${LANDING_FACTS.slice(0, 158)}…`
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

/** The hero object: facts are typed, the path draws, then the result and its sources. Loops. */
function Demo() {
  const reduced = useReducedMotion()
  const [step, setStep] = useState({ run: 0, typed: 0, path: false, result: false, sources: false })

  useEffect(() => {
    if (reduced) return
    let live = true
    let typing: ReturnType<typeof setInterval>
    const set = (patch: Partial<typeof step>) => live && setStep((s) => ({ ...s, ...patch }))
    const type = () =>
      new Promise<void>((done) => {
        let n = 0
        typing = setInterval(() => {
          n += 4
          set({ typed: n })
          if (n >= DEMO_FACTS.length) {
            clearInterval(typing)
            done()
          }
        }, 33)
      })
    const play = async () => {
      await wait(700)
      for (let run = 1; live; run++) {
        set({ run, typed: 0, path: false, result: false, sources: false })
        await type()
        await wait(250)
        set({ path: true })
        await wait(800)
        set({ result: true })
        await wait(600)
        set({ sources: true })
        await wait(7000)
      }
    }
    void play()
    return () => {
      live = false
      clearInterval(typing)
    }
  }, [reduced])

  const facts = reduced ? DEMO_FACTS : DEMO_FACTS.slice(0, step.typed)

  return (
    <Reveal className={cx('frame demo', (reduced || step.result) && 'is-result', (reduced || step.sources) && 'is-sources')} d={2} role="figure" aria-label="Example analysis, animated">
      <div className="frame__out">
        <div className="frame__in">
          <div className="demo__bar">
            <i />
            <i />
            <i />
            <span>Analyze · Ilyin v. [Respondent State] · 3 Mar 2021</span>
          </div>
          <div className="demo__body">
            <div className="demo__facts">{facts}</div>
            <div className="demo__res">
              <h3>Article 5: Right to liberty</h3>
              <Badge tone="ok">Likely applies</Badge>
            </div>
            <PathDiagram key={step.run} paths={DEMO_PATHS} small show={reduced || step.path} cite={(n) => <span className="cite">{n}</span>} />
            <div className="demo__src">
              <div className="mini-src">
                <span className="cite">1</span>
                <span>
                  <small>Convention, Article 5 § 4</small>“… the lawfulness of his detention shall be decided speedily by a court …”
                </span>
              </div>
              <div className="mini-src">
                <span className="cite">2</span>
                <span>
                  <small>Past case, LexGLUE #8698</small>“… he unsuccessfully appealed against the court decisions prolonging the pre-trial detention or house arrest.”
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Reveal>
  )
}

function Hero() {
  const [ref, seen] = useInView<HTMLHeadingElement>()
  const delay = (i: number): CSSProperties => ({ transitionDelay: `${i * 0.055}s` })
  return (
    <section className="hero">
      <div className="wrap hero__in">
        <div className="hero__copy">
          <Reveal as="span" className="kicker">
            <span>
              Courts have flagged AI-invented citations in 2,419 cases.{' '}
              <a href="https://www.damiencharlotin.com/hallucinations/" style={{ color: 'inherit', whiteSpace: 'nowrap' }}>
                Source, 12 Dec 2026
              </a>
            </span>
          </Reveal>
          <h1 ref={ref} className={cx('display words', seen && 'is-in')}>
            {['Stand', 'by', 'the'].map((word, i) => (
              <span key={word}>
                <span className="w" style={delay(i)}>
                  {word}
                </span>{' '}
              </span>
            ))}
            <span className="hl w" style={delay(3)}>
              source.
              <span className="caret" aria-hidden="true" />
            </span>
          </h1>
          <Reveal as="p" className="lead" d={2}>
            Describe what happened. Stare finds the provisions that apply, reads the law as it stood on your date, and shows the path and the sources behind every answer, so you can check it in ten seconds.
          </Reveal>
          <Reveal className="hero__ctas" d={3}>
            <span className="lift">
              <Link className="btn btn--primary" to="/app/analyze">
                Try the demo <ArrowIcon />
              </Link>
            </span>
            <Link className="btn btn--secondary" to="/#how">
              See how it works
            </Link>
          </Reveal>
          <Reveal className="proof" d={4}>
            <span className="chip"><PixelIcon name="graph" size={14} />Graph stored in HydraDB</span>
            <span className="chip"><PixelIcon name="search" size={14} />Benchmarked on LexGLUE</span>
          </Reveal>
        </div>
        <Demo />
      </div>
    </section>
  )
}

const BELT: [string, string][] = [
  ['ART 2', 'Right to life'], ['ART 3', 'Prohibition of torture'], ['ART 5', 'Right to liberty and security'], ['ART 6', 'Right to a fair trial'],
  ['ART 8', 'Respect for private and family life'], ['ART 9', 'Freedom of thought, conscience and religion'], ['ART 10', 'Freedom of expression'],
  ['ART 11', 'Freedom of assembly and association'], ['ART 14', 'Prohibition of discrimination'], ['P1-1', 'Protection of property'],
]

function Belt() {
  return (
    <div className="belt" aria-hidden="true">
      <div className="belt__track">
        {[0, 1].flatMap((copy) =>
          BELT.map(([id, title]) => (
            <span className="belt__item" key={`${copy}-${id}`}>
              <b>{id}</b>
              {title}
            </span>
          )),
        )}
      </div>
    </div>
  )
}

const COMPARE: { no: string; icon: PixelName; yes: [string, string, string] }[] = [
  { no: 'A confident paragraph.', icon: 'graph', yes: ['A ', 'path you can follow', ': facts, then legal concepts and similar past cases, then the provision.'] },
  { no: 'Sources you still have to find.', icon: 'quote', yes: ['', 'Numbered quotes', ' from the Convention and from past judgments, one click from each claim.'] },
  { no: 'Today’s law, whatever your date.', icon: 'calendar', yes: ['The ', 'version in force', ' on the date that matters, and what changed after it.'] },
  { no: 'Forgets the matter when you close the tab.', icon: 'clock', yes: ['Keeps your matters and ', 'flags changes', ' to the law they rely on.'] },
]

function Compare() {
  return (
    <section className="sec">
      <div className="wrap">
        <div className="sec-head">
          <Reveal as="h2" className="h2">
            Fluent is not the same as <span className="hl">right.</span>
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            Lawyers check every citation. An answer that sounds sure but can’t be traced creates work instead of saving it. Stare is built the other way round.
          </Reveal>
        </div>
        <div className="cmp">
          <div className="cmp__head">
            <span>A typical chatbot answer</span>
            <span>
              <Brand size={16} />A Stare answer
            </span>
          </div>
          {COMPARE.map((row) => (
            <Reveal key={row.icon} className="cmp__row">
              <p className="cmp__no">{row.no}</p>
              <p className="cmp__yes">
                <PixelIcon name={row.icon} />
                <span>
                  {row.yes[0]}
                  <span className="hl">{row.yes[1]}</span>
                  {row.yes[2]}
                </span>
              </p>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  )
}

const seeded = () => {
  let seed = 11
  return () => (seed = (seed * 16807) % 2147483647) / 2147483647
}

/** A faint web of nodes with one highlighted route, from the facts to Article 5. */
function GraphArt() {
  const reduced = useReducedMotion()
  // A phone gets a tall drawing of its own: shrinking the wide one makes its labels unreadable.
  const narrow = useMediaQuery('(max-width: 640px)')
  const W = narrow ? 340 : 640
  const H = narrow ? 440 : 470
  const rnd = seeded()
  const dots = Array.from({ length: 52 }, () => ({ x: 24 + rnd() * (W - 48), y: 24 + rnd() * (H - 48), r: 1.6 + rnd() * 2.2 }))
  const links = dots.flatMap((n, i) =>
    dots
      .map((m, j) => ({ j, d: (m.x - n.x) ** 2 + (m.y - n.y) ** 2 }))
      .sort((a, b) => a.d - b.d)
      .slice(1, 3)
      .filter(({ j }) => j > i)
      .map(({ j }) => [n, dots[j]] as const),
  )
  const at = narrow
    ? [[170, 62], [100, 190], [240, 288], [170, 406]]
    : [[82, 235], [300, 125], [300, 350], [548, 235]]
  const hot = ['Facts', '“pre-trial detention”', '40 similar cases', 'Article 5'].map((l, i) => ({ x: at[i][0], y: at[i][1], l }))
  return (
    <svg className="graph" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" role="img" aria-label="Graph: the facts lead to the concept pre-trial detention and to 40 similar cases, and both lead to Article 5">
      {links.map(([a, b], i) => (
        <line key={i} className="ge" x1={a.x} y1={a.y} x2={b.x} y2={b.y} />
      ))}
      {dots.map((n, i) => (
        <rect key={i} className="gn" x={n.x - n.r} y={n.y - n.r} width={n.r * 2} height={n.r * 2} />
      ))}
      {[[0, 1], [0, 2], [1, 3], [2, 3]].map(([a, b], k) => (
        <g key={k}>
          <path id={`hp${k}`} className="he" d={`M${hot[a].x} ${hot[a].y} L${hot[b].x} ${hot[b].y}`} />
          {!reduced && (
            <rect width="8" height="8" x="-4" y="-4" fill="var(--color-hl)" stroke="var(--color-green)" strokeWidth="1">
              <animateMotion dur={`${1.8 + k * 0.25}s`} repeatCount="indefinite" begin={`${k * 0.35}s`}>
                <mpath href={`#hp${k}`} />
              </animateMotion>
            </rect>
          )}
        </g>
      ))}
      {hot.map((h, i) => {
        const w = h.l.length * (narrow ? 8.4 : 7.4) + 20
        const tx = Math.min(W - w / 2 - 8, Math.max(w / 2 + 8, h.x))
        return (
          <g key={h.l}>
            <rect className="hn" x={h.x - 8} y={h.y - 8} width="16" height="16" style={i === 3 ? { fill: 'var(--color-hl)', stroke: 'var(--color-green)', strokeWidth: 2 } : undefined} />
            <rect className="lab-bg" x={tx - w / 2} y={h.y - 44} width={w} height="26" rx="4" stroke="var(--color-rule-2)" />
            <text className="lab" x={tx} y={h.y - 26} textAnchor="middle">
              {h.l}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

const STEPS = [
  { title: 'Describe the matter', text: 'Write the facts as you would in a case note and pick the key date, the one that decides which law applies. Names can stay out.' },
  { title: 'Walk the graph', text: 'The facts are matched to legal concepts and to the 50 most similar past cases, then followed to the provisions they engage.' },
  { title: 'Check the answer', text: 'Each provision arrives with its path, numbered sources and the version in force. Verify it, or send it back for review.' },
]
const STEP_MS = 6500

function HowItWorks() {
  const reduced = useReducedMotion()
  const [ref, seen] = useInView<HTMLDivElement>(30)
  const [{ step, cycle }, setStep] = useState({ step: 0, cycle: 0 })
  const [paused, setPaused] = useState(false)
  const typed = useTypewriter(LANDING_FACTS, seen, 110)
  const auto = seen && !paused && !reduced

  useEffect(() => {
    if (!auto) return
    const timer = setTimeout(() => setStep((s) => ({ step: (s.step + 1) % 3, cycle: s.cycle + 1 })), STEP_MS)
    return () => clearTimeout(timer)
  }, [auto, step, cycle])

  const show = (i: number) => setStep((s) => ({ step: i, cycle: s.cycle + 1 }))
  const panel = (i: number) => ({ className: cx('stage__p', step === i && 'is-on'), role: 'tabpanel', id: `how-panel-${i}`, inert: step !== i })

  return (
    <section className="sec on-green" id="how">
      <div className="wrap">
        <div className="sec-head">
          <Reveal as="h2" className="h2">
            From facts to provision, <em className="i">in plain view.</em>
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            Three steps. Each one leaves a trace you can open and check.
          </Reveal>
        </div>
        <div ref={ref}>
          <Reveal d={1}>
            <div
              className={cx('how', paused && 'is-paused')}
              onMouseEnter={() => setPaused(true)}
              onMouseLeave={() => {
                setPaused(false)
                show(step)
              }}
            >
              <div className="how__steps" role="tablist" aria-label="How Stare works">
                {STEPS.map((s, i) => (
                  <button key={s.title} type="button" className="step" role="tab" aria-selected={step === i} aria-controls={`how-panel-${i}`} style={{ '--dur': `${STEP_MS}ms` } as CSSProperties} onClick={() => show(i)}>
                    <h3>{s.title}</h3>
                    <p>{s.text}</p>
                    {auto && <span key={cycle} className="step__bar" />}
                  </button>
                ))}
              </div>
              <div className="stage">
                <div {...panel(0)}>
                  <div className="compose">
                    <div className="compose__text">{typed}</div>
                    <div className="compose__bar">
                      <span className="chip"><PixelIcon name="calendar" size={14} />3 Mar 2021</span>
                      <span className="chip">ECHR</span>
                      <span className="btn btn--primary btn--sm" aria-hidden="true">
                        Analyze
                      </span>
                    </div>
                  </div>
                  <p className="small">Up to 16,000 characters. The key date sets which version of the law Stare reads.</p>
                </div>
                <div {...panel(1)} style={{ padding: 0 }}>
                  <GraphArt />
                </div>
                <div {...panel(2)}>
                  <div className="flex flex-wrap items-start gap-3">
                    <h3 className="h3" style={{ flex: '1 1 240px' }}>
                      Article 5: Right to liberty and security
                    </h3>
                    <Badge tone="ok">Likely applies</Badge>
                  </div>
                  <p className="body">
                    Fourteen months of detention without review engage the right to trial within a reasonable time <span className="cite">1</span> and to a speedy court review <span className="cite">1</span>
                    <span className="cite">2</span>.
                  </p>
                  <PathDiagram key={step === 2 ? cycle : 'idle'} paths={HOW_PATHS} small show={step === 2} />
                  <div className="force2">
                    <div style={{ background: 'var(--color-green-tint)' }}>
                      <div className="small" style={{ color: 'var(--color-green)' }}>
                        Final decision before 1 Feb 2022
                      </div>
                      <b>Filing limit 6 months</b>
                    </div>
                    <div style={{ background: 'var(--color-paper)' }}>
                      <div className="small">On or after 1 Feb 2022</div>
                      <b>4 months</b>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  )
}

function DateTile() {
  const [date, setDate] = useState<'before' | 'after'>('before')
  const [touched, setTouched] = useState(false)
  const months = date === 'before' ? '6' : '4'
  return (
    <Reveal as="article" className="tile tile--4">
      <div className="date-row">
        <h3>The date changes the answer.</h3>
        <Seg
          label="Date of the final domestic decision"
          options={[{ value: 'before', label: '28 Jan 2022' }, { value: 'after', label: '1 Mar 2022' }]}
          value={date}
          onChange={(value) => {
            setDate(value)
            setTouched(true)
          }}
        />
      </div>
      <div className="limit" aria-live="polite">
        <b key={date} className={touched ? 'flip' : undefined}>
          {months}
        </b>
        <span>
          months to apply
          <br />
          to the Court
        </span>
      </div>
      <p className="body">
        {date === 'before'
          ? 'The final decision came before 1 February 2022, so the old six-month limit still applies.'
          : 'Protocol No. 15 applies to final decisions taken on or after 1 February 2022: four months.'}
      </p>
    </Reveal>
  )
}

function CiteTile() {
  const [on, setOn] = useState(0)
  const marker = (n: number) => (
    <button type="button" className={cx('cite', on === n && 'is-active')} aria-label={`Show source ${n}`} aria-pressed={on === n} onClick={() => setOn(n)} onMouseEnter={() => setOn(n)} onFocus={() => setOn(n)}>
      {n}
    </button>
  )
  return (
    <Reveal as="article" className="tile tile--2 cite-demo">
      <h3>Every claim has a number.</h3>
      <p className="claim">
        A detained person can ask a court to review it {marker(1)}. Release has been refused on the gravity of the charges alone {marker(2)}.
      </p>
      <div className={cx('cite-q', on === 1 && 'is-on')}>
        <small>1 · Convention, Article 5 § 4</small>“… the lawfulness of his detention shall be decided speedily by a court …”
      </div>
      <div className={cx('cite-q', on === 2 && 'is-on')}>
        <small>2 · Past case, LexGLUE #6369</small>“… rejected them on the ground of the gravity of charges.”
      </div>
    </Reveal>
  )
}

function SignoffTile() {
  const [verified, setVerified] = useState(false)
  return (
    <Reveal as="article" className="tile tile--4" d={1}>
      <div className="date-row">
        <h3>Counsel signs off.</h3>
        {!verified && (
          <span className="lift">
            <button className="btn btn--primary btn--sm" type="button" onClick={() => setVerified(true)}>
              Mark Article 5 verified
            </button>
          </span>
        )}
        <span className={cx('stamp', verified && 'is-on')} role="status">
          {verified && (
            <>
              <PixelIcon name="check" size={18} />
              Verified
            </>
          )}
        </span>
      </div>
      <div className="audit">
        <div>
          <time>14:02</time>
          <span>Analysis 3: Art. 5 likely, Art. 6 and 10 review</span>
          <Badge tone="muted">engine</Badge>
        </div>
        <div>
          <time>15:08</time>
          <span>Note: charged on 5 Mar 2021</span>
          <Badge tone="muted">A. Novak</Badge>
        </div>
        {verified && (
          <div className="new">
            <time>15:10</time>
            <span>Article 5 verified</span>
            <Badge tone="ok">A. Novak</Badge>
          </div>
        )}
      </div>
      <p className="small">Every answer and every decision is logged with the model, the graph snapshot and the sources used.</p>
    </Reveal>
  )
}

function Bento() {
  return (
    <section className="sec" id="check">
      <div className="wrap">
        <div className="sec-head">
          <Reveal as="h2" className="h2">
            Made for the <span className="hl">ten-second check.</span>
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            Four details that turn an answer into something a lawyer can sign off on. Try them.
          </Reveal>
        </div>
        <div className="bento">
          <DateTile />
          <Reveal as="article" className="tile tile--2 tile--green" d={1}>
            <h3>Law Watch keeps up.</h3>
            <ol className="tl">
              <li className="new"><time>1 Feb 2022</time><b>Filing limit cut to 4 months</b></li>
              <li><time>1 Aug 2021</time><b>Protocol No. 15 in force</b></li>
              <li><time>1 Jun 2010</time><b>“Significant disadvantage” test</b></li>
            </ol>
            <p className="small">Each matter is checked against the pack’s change log from the day it was opened.</p>
          </Reveal>
          <CiteTile />
          <SignoffTile />
        </div>
      </div>
    </section>
  )
}

function Numbers() {
  const { data } = useAsync(() => api.benchmark(), 'landing')
  const [task, setTask] = useState<Task>('B')
  const [ref, seen] = useInView<HTMLDivElement>()
  const board = data?.boards.find((b) => b.task === task)
  const asof = data?.asof
  return (
    <section className="sec on-green" id="numbers">
      <div className="wrap">
        <div className="sec-head" style={{ maxWidth: 780 }}>
          <Reveal as="h2" className="h2">
            Level with vector RAG on the test. And every answer <span className="hl">shows its work.</span>
          </Reveal>
          <Reveal as="p" className="lead" d={1}>
            Micro-F1 on which Convention articles a case raises, on the same {data?.cases ?? 300} frozen test cases, with the same model. The graph system matched a strong vector RAG baseline and the model alone, within noise.
          </Reveal>
        </div>
        <div className="bm-grid">
          <div style={{ display: 'grid', gap: 28 }}>
            <Reveal className="justify-self-start">
              <Seg label="Task" options={[{ value: 'B', label: 'Articles alleged' }, { value: 'A', label: 'Violations found' }]} value={task} onChange={setTask} />
            </Reveal>
            <div ref={ref} className={cx('bars', seen && 'is-in')}>
              {board?.scores.map((s) => (
                <div key={`${task}-${s.system}`} className={cx('bar', s.system === 'graph' && 'bar--us')}>
                  <div className="bar__n">
                    {s.name}
                    <small>{s.detail}</small>
                  </div>
                  <div className="bar__t">
                    <div className="bar__f" style={{ '--w': `${s.micro}%` } as CSSProperties} />
                  </div>
                  <CountUp as="div" className="bar__v num" to={s.micro} decimals={1} />
                </div>
              ))}
            </div>
          </div>
          <div style={{ display: 'grid', gap: 24 }}>
            {asof && asof.graph_correct !== null && (
              <Reveal className="stat">
                <CountUp as="b" to={asof.graph_correct} decimals={0} suffix={`/${asof.questions_total}`} />
                <span className="small">
                  date questions answered by the graph, against {asof.rag_correct}/{asof.questions_total} for vector RAG, both on {asof.model}. Our own supplementary set, built from the Protocol texts; see <a href={`${REPO_URL}/blob/main/docs/adr/0011-evidence-table-and-as-of-check.md`} style={{ color: 'inherit' }}>ADR 0011</a> for its limits.
                </span>
              </Reveal>
            )}
            <Reveal as="span">
              <Link className="btn btn--line-green" to="/benchmark">
                See the full benchmark <ArrowIcon />
              </Link>
            </Reveal>
          </div>
        </div>
      </div>
    </section>
  )
}

const FAQ: [string, ReactNode][] = [
  ['What does Stare do?', 'From the facts of a matter, Stare lists the provisions of the European Convention on Human Rights that are likely to apply. Each comes with the path that led to it, numbered quotes from the law and from past cases, and the version of the law in force on the date you give.'],
  ['Is this legal advice?', 'No. It is a research tool for people trained to check sources. Every answer is meant to be verified, and anything the graph does not back is marked “needs review” on purpose.'],
  ['Can Stare invent a citation?', 'Every numbered citation has to resolve to a real document: an article of the Convention or a past case in the dataset. If the model cites something that doesn’t resolve, Stare hides it and tells you, instead of showing it. Resolving means the document exists, not that it proves the point, so read it. Courts take this seriously: in Mata v. Avianca (New York, 2023) lawyers were sanctioned over six invented cases, and in 2026 India’s Supreme Court called unverified AI precedents misconduct.'],
  ['Where do the sources come from?', 'The Convention text comes from the Council of Europe’s official version. The 9,000 past cases are European Court of Human Rights judgments from 2001 to 2016 in the public LexGLUE dataset. The dataset carries no case names, so past cases are cited by their dataset number.'],
  ['Why a graph, and not just vector search?', 'Vector search finds similar text. The graph adds structure: which concepts engage which articles, how often similar cases alleged an article compared with cases in general, and which version of a rule was in force when. That structure is what lets Stare show a path instead of a guess.'],
  ['How accurate is it?', 'On 300 frozen test cases, micro-F1 on which articles a case raises was 81.0 for Stare, 80.7 for vector RAG and 82.1 for the model alone. None of those differences is statistically significant: the graph system matched both, within noise. The likely reason is that the model already knows the Convention well, so retrieval adds little on this task. On development cases Stare trailed vector RAG, 84.3 against 86.4. What Stare adds is an answer you can check.'],
  ['How did you keep the benchmark fair?', 'The test case ids were frozen at random before any system existed. All tuning used development data. Every system used the same pinned model and the same budget for the facts, and each ran once on the test cases. Every run is logged, including the ones that lost, and both micro and macro F1 are reported.'],
  ['What do “strong support” and “lift” mean?', 'Lift is how much more often the most similar past cases alleged an article than cases in general: lift 2.8× means 2.8 times the usual rate. Support (strong, moderate or weak) sums up the graph’s evidence. Stare shows these words and numbers instead of an invented confidence percentage.'],
  ['What happens to the facts I type?', 'They are sent to the language model (Gemini, on its free tier) to write the answer, and answers are cached so the same question is free next time. Please don’t paste confidential client information into the public demo.'],
  ['Why does the first answer take a minute?', 'The demo runs on a free server that sleeps when nobody is using it. The first request wakes it up and loads the graph. After that, answers take seconds.'],
  ['Which law does it cover?', 'The European Convention on Human Rights, which binds 46 countries, is benchmarked. A preview pack shows how a replaced code works: India’s Indian Penal Code and the Bharatiya Nyaya Sanhita that replaced it on 1 July 2024.'],
  ['What does HydraDB do here?', 'HydraDB stores the legal graph: the articles, about 175 legal concepts, 9,000 past cases and the dated versions of rules, around 9,300 nodes and 24,500 edges. Stare walks that graph for every answer.'],
  ['Can I run it myself?', <>Yes. The code and the benchmark are open source. <code>make eval</code> rebuilds the result tables from the cached answers, with no API key.</>],
]

/** `name` already does this in current browsers; older iPhones need telling. */
function onlyOneOpen(opened: HTMLDetailsElement) {
  if (!opened.open) return
  opened.parentElement?.querySelectorAll('details[open]').forEach((other) => {
    if (other !== opened) other.removeAttribute('open')
  })
}

function Faq() {
  return (
    <section className="sec" id="faq">
      <div className="wrap faq">
        <div className="faq__aside">
          <Reveal as="h2" className="h2">
            Questions, answered.
          </Reveal>
          <Reveal as="p" className="body" d={1} style={{ marginTop: 18 }}>
            What it does, where the sources come from and how we measured it. Something missing? <a href={REPO_URL}>Open an issue on GitHub.</a>
          </Reveal>
        </div>
        <Reveal d={1}>
          {FAQ.map(([question, answer], i) => (
            // one name for all: opening a question closes the one that was open
            <details key={question} className="qa" name="faq" open={i === 0} onToggle={(e) => onlyOneOpen(e.currentTarget)}>
              <summary>
                {question}
                <i />
              </summary>
              <div className="qa__a">{answer}</div>
            </details>
          ))}
        </Reveal>
      </div>
    </section>
  )
}

export function Landing() {
  useTitle('Stare: stand by the source')
  return (
    <div className="pg-landing">
      <Header variant="site" />
      <main id="main">
        <Hero />
        <Belt />
        <Compare />
        <HowItWorks />
        <Bento />
        <Numbers />
        <Faq />
      </main>
      <Footer />
    </div>
  )
}
