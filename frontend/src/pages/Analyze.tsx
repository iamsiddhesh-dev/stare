import { useCallback, useEffect, useRef, useState } from 'react'
import { useLocation, useSearchParams } from 'react-router-dom'
import { api, ApiError, isMock } from '../api'
import { EXAMPLES, SAMPLE_DATE, SAMPLE_FACTS } from '../api/sample'
import type { AnalyzeRequest, AnalyzeResponse, PackId } from '../api/types'
import { PixelIcon } from '../components/art'
import { Header } from '../components/chrome'
import { clock, cx, day } from '../lib/format'
import { prefersReducedMotion, useTitle } from '../lib/hooks'
import { PackNotice } from './analyze/PackNotice'
import { Result } from './analyze/Result'
import { EMPTY_REQUEST, FACTS_LIMIT, KEY_DATE_HINT, MIN_KEY_DATE, PACKS, packName } from './analyze/shared'

type View = 'compose' | 'waking' | 'loading' | 'error' | 'result'

const WAKE_ESTIMATE_S = 60
const WAKE_LIMIT_S = 300 // a cold start on a tenth of a core can pass three minutes
const STEP_MS = 650
const MODEL_RETRY_MS = 5000

const wait = (ms: number, signal: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const timer = setTimeout(resolve, ms)
    signal.addEventListener('abort', () => {
      clearTimeout(timer)
      reject(signal.reason)
    }, { once: true })
  })

/** Development preview of one screen with sample data: `/app/analyze#result` and so on. */
const PREVIEWS = ['waking', 'loading', 'error', 'result', 'review', 'flagged'] as const

export default function Analyze() {
  useTitle('Analyze · Stare')
  const location = useLocation()
  const [params] = useSearchParams()
  const savedRun = params.get('run')
  const preview = isMock ? PREVIEWS.find((p) => `#${p}` === location.hash) : undefined
  // A new address (another run, a preview, "Analyze" in the menu) starts the screen afresh.
  return <Screen key={`${location.key}-${preview}-${savedRun}`} preview={preview} savedRun={savedRun} />
}

function Screen({ preview, savedRun }: { preview?: (typeof PREVIEWS)[number]; savedRun: string | null }) {
  const sample: AnalyzeRequest = { facts: SAMPLE_FACTS, date: SAMPLE_DATE, pack: 'echr' }
  const [draft, setDraft] = useState<AnalyzeRequest>(preview ? sample : EMPTY_REQUEST)
  const [submitted, setSubmitted] = useState<AnalyzeRequest>(preview ? sample : EMPTY_REQUEST)
  const [view, setView] = useState<View>(() => {
    if (preview === 'waking' || preview === 'loading' || preview === 'error') return preview
    return preview || savedRun ? 'loading' : 'compose'
  })
  const [result, setResult] = useState<AnalyzeResponse | null>(null)
  const [error, setError] = useState<ApiError | null>(() =>
    preview === 'error'
      ? new ApiError({ code: 'llm_unavailable', message: 'The language model did not answer.', ref: 'req_7f2c91', at: '2026-12-13T14:02:00+05:30' })
      : null,
  )
  const running = useRef<AbortController | null>(null)

  const fail = useCallback((cause: unknown) => {
    setError(cause instanceof ApiError ? cause : new ApiError({ code: 'unknown', message: 'Something went wrong.', ref: '-', at: new Date().toISOString() }))
    setView('error')
  }, [])

  const run = useCallback(async (request: AnalyzeRequest) => {
    running.current?.abort()
    const controller = new AbortController()
    running.current = controller
    const { signal } = controller
    setSubmitted(request)
    setDraft({ facts: request.facts, date: request.date, pack: request.pack })
    window.scrollTo(0, 0)
    try {
      const ready = async () => (await api.health().catch(() => null))?.status === 'ready'
      let up = await ready()
      signal.throwIfAborted()
      if (!up) {
        setView('waking')
        const started = Date.now()
        while (!up) {
          if (Date.now() - started > WAKE_LIMIT_S * 1000) {
            throw new ApiError({ code: 'engine_unavailable', message: 'The engine did not wake up. It may be down for a while.', ref: '-', at: new Date().toISOString() })
          }
          await wait(1000, signal)
          up = await ready()
        }
      }
      signal.throwIfAborted()
      setView('loading')
      // the free model is sometimes overloaded for a moment: ask once more before saying so
      const response = await api.analyze(request, signal).catch(async (cause) => {
        if (!(cause instanceof ApiError) || cause.code !== 'llm_unavailable') throw cause
        await wait(MODEL_RETRY_MS, signal)
        return api.analyze(request, signal)
      })
      setResult(response)
      setView('result')
      window.scrollTo(0, 0)
    } catch (cause) {
      if (!signal.aborted) fail(cause)
    }
  }, [fail])

  const open = preview === 'result' || preview === 'review' || preview === 'flagged' ? 'run_ilyin_03' : savedRun

  useEffect(() => {
    if (!open) return
    let live = true
    api.getAnalysis(open).then(
      (response) => {
        if (!live) return
        if (preview === 'flagged') {
          // the preview shows what a removed citation looks like
          const past = { ref: 'LexGLUE #91277', reason: 'a past case that is not among the sources' }
          response.provisions[0]?.citations.hidden.push(past)
        }
        const request = { facts: response.facts, date: response.date, pack: response.pack }
        setSubmitted(request)
        setDraft(request)
        setResult(response)
        setView('result')
      },
      (cause) => live && fail(cause),
    )
    return () => {
      live = false
    }
  }, [open, preview, fail])

  useEffect(() => () => running.current?.abort(), [])

  // A free host sleeps when idle: start waking it while the facts are still being typed.
  useEffect(() => {
    api.health().catch(() => {})
  }, [])

  const toCompose = () => {
    running.current?.abort()
    setView('compose')
  }

  return (
    <div className="pg-analyze">
      <Header variant="app" />
      <main id="main">
        {view === 'compose' && <Compose draft={draft} onChange={setDraft} onSubmit={() => void run(draft)} />}
        {(view === 'waking' || view === 'loading' || view === 'error') && (
          <section className="v" aria-live="polite">
            <div className="col">
              {submitted.facts && (
                <div className="sum">
                  <p>{submitted.facts}</p>
                  <button className="btn btn--ghost btn--sm" type="button" onClick={toCompose}>
                    Edit
                  </button>
                  <div className="sum__chips">
                    <span className="chip">{day(submitted.date)}</span>
                    <span className="chip">{packName(submitted.pack)}</span>
                  </div>
                </div>
              )}
              {view === 'waking' && <Waking onCancel={toCompose} />}
              {view === 'loading' && <Progress date={submitted.date} />}
              {view === 'error' && error && (
                <Failed
                  error={error}
                  retry={submitted.facts ? () => void run({ ...submitted, mode: 'full' }) : null}
                  graphOnly={submitted.facts ? () => void run({ ...submitted, mode: 'graph_only' }) : null}
                  edit={toCompose}
                />
              )}
            </div>
          </section>
        )}
        {view === 'result' && result && (
          <Result
            key={result.run_id}
            result={result}
            reviewFirst={preview === 'review'}
            onRerun={(request) => void run(request)}
            onNew={() => {
              setDraft(EMPTY_REQUEST)
              setView('compose')
              window.scrollTo(0, 0)
            }}
          />
        )}
      </main>
    </div>
  )
}

function Compose({ draft, onChange, onSubmit }: {
  draft: AnalyzeRequest
  onChange: (draft: AnalyzeRequest) => void
  onSubmit: () => void
}) {
  const facts = useRef<HTMLTextAreaElement>(null)
  const preview = draft.pack !== 'echr'
  return (
    <section className="v" aria-label="New analysis">
      <div className="col">
        <div style={{ display: 'grid', gap: 12 }}>
          <h1 className="h1">What happened, and when?</h1>
          <p className="lead">Write the facts as you would in a case note. Stare returns the provisions that apply, each with its path, its sources and the version in force on your date.</p>
        </div>
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault()
            if (draft.facts.trim()) onSubmit()
            else facts.current?.focus()
          }}
        >
          <label className="sr" htmlFor="facts">
            Facts of the matter
          </label>
          <textarea
            id="facts"
            ref={facts}
            required
            maxLength={FACTS_LIMIT}
            value={draft.facts}
            onChange={(e) => onChange({ ...draft, facts: e.target.value })}
            placeholder="Who did what, when and where. Include dates, detention periods, decisions and refusals. Write in English. Names can stay out."
          />
          <div className="composer__meta">
            {draft.facts.length.toLocaleString('en-GB')} / {FACTS_LIMIT.toLocaleString('en-GB')} characters
            {draft.facts.length >= FACTS_LIMIT && <b role="status"> · limit reached: any text beyond it was left out</b>}
          </div>
          <div className="composer__bar">
            <label className="mini-field mini-field--date">
              <span>Key date</span>
              <input className="input" type="date" required min={MIN_KEY_DATE} aria-describedby="date-hint" value={draft.date} onChange={(e) => onChange({ ...draft, date: e.target.value })} />
            </label>
            <div className="mini-field">
              <label className="sr" htmlFor="pack">
                Law pack
              </label>
              <select className="select" id="pack" value={draft.pack} onChange={(e) => onChange({ ...draft, pack: e.target.value as PackId })}>
                {PACKS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
            <span className="go lift">
              <button className="btn btn--primary" type="submit" disabled={preview}>
                Analyze
              </button>
            </span>
          </div>
          {preview && <PackNotice className="composer__hint" />}
          <p className="composer__hint" id="date-hint">
            <b>Key date:</b> {KEY_DATE_HINT}
          </p>
        </form>
        <div className="samples">
          <span>Try an example:</span>
          {EXAMPLES.map((example) => (
            <button
              key={example.label}
              type="button"
              aria-pressed={draft.facts === example.facts}
              onClick={() => {
                onChange({ facts: example.facts, date: example.date, pack: 'echr' })
                // show the filled form, without opening a phone's keyboard over it
                facts.current?.form?.scrollIntoView({ behavior: prefersReducedMotion() ? 'instant' : 'smooth', block: 'nearest' })
              }}
            >
              {example.label}
            </button>
          ))}
        </div>
        <div className="helps">
          <div className="help">
            <PixelIcon name="graph" />
            <span><b>The path</b>Facts to concepts and similar cases to the provision.</span>
          </div>
          <div className="help">
            <PixelIcon name="quote" />
            <span><b>The sources</b>Numbered quotes, one click from each claim.</span>
          </div>
          <div className="help">
            <PixelIcon name="calendar" />
            <span><b>The date</b>The law as it stood then, and what changed.</span>
          </div>
        </div>
      </div>
    </section>
  )
}

function Waking({ onCancel }: { onCancel: () => void }) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [])
  // The estimate is a guess, so the bar stops short until the engine answers.
  const share = Math.min(95, (seconds / WAKE_ESTIMATE_S) * 100)
  const time = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
  return (
    <div className="panel">
      <div className="server" aria-hidden="true">
        <PixelIcon name="server" />
        <span className="zz">
          <span>z</span>
          <span>z</span>
          <span>z</span>
        </span>
      </div>
      <h1 className="h1 h1--panel">Waking up the engine…</h1>
      <p className="body">Stare runs on a free server that sleeps when nobody is using it. The first request usually takes about a minute, sometimes longer, while it loads the graph. After that, answers take seconds.</p>
      <div className="meter">
        <div className="meter__t" role="progressbar" aria-label="Starting the engine" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(share)}>
          <div className="meter__f" style={{ width: `${share}%` }} />
        </div>
        <div className="meter__l">
          <span>Loading the graph snapshot</span>
          <span>{time} of about 1:00</span>
        </div>
      </div>
      <div className="note">
        <PixelIcon name="check" />
        Your facts are kept. The analysis starts by itself as soon as the engine is ready.
      </div>
      <button className="btn btn--secondary btn--sm" type="button" onClick={onCancel}>
        Cancel
      </button>
    </div>
  )
}

/** The engine answers in one request, so these steps are paced here and the last waits for it. */
function Progress({ date }: { date: string }) {
  const steps = [
    'Read the facts',
    'Found the 50 most similar past cases',
    'Walked the graph: concepts and precedents',
    `Checked the law in force on ${day(date)}`,
    'Wrote the answer with numbered sources',
  ]
  const [now, setNow] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => setNow((n) => Math.min(steps.length - 1, n + 1)), STEP_MS)
    return () => clearInterval(timer)
  }, [steps.length])
  return (
    <div className="panel">
      <h1 className="h1 h1--panel">Reading the law for your facts</h1>
      <div className="meter">
        <div className="meter__t">
          <div className="meter__f" style={{ width: `${((now + 0.5) / steps.length) * 100}%` }} />
        </div>
      </div>
      <ol className="steps">
        {steps.map((step, i) => (
          <li key={step} className={cx(i < now && 'done', i === now && 'now')} aria-current={i === now ? 'step' : undefined}>
            <i />
            {step}
          </li>
        ))}
      </ol>
    </div>
  )
}

function Failed({ error, retry, graphOnly, edit }: {
  error: ApiError
  retry: (() => void) | null
  graphOnly: (() => void) | null
  edit: () => void
}) {
  const model = error.code === 'llm_unavailable'
  if (error.code === 'not_found') {
    // an old link: the demo server keeps saved work only until it restarts
    return (
      <div className="panel" role="alert">
        <div className="err-h">
          <PixelIcon name="warning" />
          That analysis is not here
        </div>
        <p className="body">The demo keeps saved analyses only until its server restarts. Run the facts again to get it back.</p>
        <div className="flex flex-wrap gap-2.5">
          <span className="lift">
            <button className="btn btn--primary btn--sm" type="button" onClick={edit}>
              Start a new analysis
            </button>
          </span>
        </div>
      </div>
    )
  }
  const canRetry = error.code !== 'pack_unavailable' && retry
  return (
    <div className="panel" role="alert">
      <div className="err-h">
        <PixelIcon name="warning" />
        The analysis did not finish
      </div>
      <p className="body">
        {model ? 'The language model did not answer. It runs on a free tier: it may be busy just now, or out of requests for the day. Try again in a minute.' : error.message} Nothing was lost: your facts, date and law pack are kept.
      </p>
      <div className="flex flex-wrap gap-2.5">
        {canRetry && (
          <span className="lift">
            <button className="btn btn--primary btn--sm" type="button" onClick={canRetry}>
              Try again
            </button>
          </span>
        )}
        {model && graphOnly && (
          <button className="btn btn--secondary btn--sm" type="button" onClick={graphOnly}>
            Show graph-only result
          </button>
        )}
        {!canRetry && (
          <button className="btn btn--secondary btn--sm" type="button" onClick={edit}>
            Edit the matter
          </button>
        )}
      </div>
      {model && <p className="small">Graph-only ranks provisions from similar past cases and the Convention graph, with paths and sources, but without the written reasoning. Treat every item in it as needing review.</p>}
      <p className="mono" style={{ color: 'var(--color-ink-3)' }}>
        ref {error.ref} · {day(error.at)}, {clock(error.at)}
      </p>
    </div>
  )
}
