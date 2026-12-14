import { useImperativeHandle, useRef, useState, type Ref } from 'react'
import { flushSync } from 'react-dom'
import type { DatedRule, InForce, Provision, RuleVersion, VerifyDecision } from '../../api/types'
import { PixelIcon } from '../../components/art'
import { PathDiagram } from '../../components/PathDiagram'
import { Badge, Seg } from '../../components/ui'
import { articleName, clock, cx, day, liftWords, percent } from '../../lib/format'
import { prefersReducedMotion } from '../../lib/hooks'
import { Cited, Guard } from './Citations'
import { Precedents } from './Precedents'

export interface Decision {
  decision: VerifyDecision
  at: string
  by: string
}

/** What the page outside can ask of the open provision: show the source with this number. */
export interface DetailHandle {
  open: (n: number) => void
}

/** Answer, Why, Sources, Precedents, In force, then verification or counsel's decision. */
export function Detail({ ref, provision, date, decision, onDecide, onOpenCase }: {
  ref?: Ref<DetailHandle>
  provision: Provision
  date: string
  decision: Decision | undefined
  onDecide: (decision: VerifyDecision, reason: string) => void
  onOpenCase: (number: number, quote: string) => void
}) {
  const { graph, sources, status } = provision
  const review = status === 'needs_review'
  const [active, setActive] = useState<number | null>(null)
  const [flash, setFlash] = useState<{ n: number; count: number }>({ n: 0, count: 0 })
  const sourcesRef = useRef<HTMLDetailsElement>(null)

  const open = (n: number) => {
    // The flash remounts the source, so render first: scrolling to the old element is cancelled.
    flushSync(() => {
      setActive(n)
      setFlash((f) => ({ n, count: f.count + 1 }))
    })
    const list = sourcesRef.current
    if (!list) return
    list.open = true
    list.querySelector(`[data-source="${n}"]`)?.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'center' })
  }

  useImperativeHandle(ref, () => ({ open }))

  const cite = (n: number) => (
    <button type="button" className={cx('cite', active === n && 'is-active')} aria-label={`Source ${n}`} onClick={() => open(n)}>
      {n}
    </button>
  )

  return (
    <>
      <div className="d-head">
        <div className="d-head__t">
          <h2>
            {articleName(provision.id)}: {provision.title}
          </h2>
          {review ? <Badge tone="warn">Needs review</Badge> : <Badge tone="ok">Likely applies</Badge>}
        </div>
        <p className="d-meta">
          {provision.confidence[0].toUpperCase() + provision.confidence.slice(1)} support
          {graph && ` · ${graph.cases_alleging} of ${graph.seeds} similar cases alleged it · ${percent(graph.share_alleged)} against ${percent(graph.prior)} of all cases · lift ${graph.lift.toFixed(1)}×`}
        </p>
      </div>

      {review && provision.review_reason && (
        <section className="d-sec" style={{ paddingTop: 0, borderTop: 0 }}>
          <div className="review">
            <b>Why this needs review.</b> {provision.review_reason}
          </div>
        </section>
      )}

      {provision.answer && (
        <section className="d-sec">
          <h3>Answer</h3>
          <p className="answer">
            <Cited text={provision.answer} cite={cite} />
          </p>
          <Guard {...provision.citations} />
        </section>
      )}

      <details className="d-sec" open>
        <summary>Why: the path</summary>
        {provision.paths.length > 0 && (
          <div className="path-wrap">
            <PathDiagram paths={provision.paths} factsNote={day(date)} cite={cite} />
          </div>
        )}
        {graph ? (
          <div className="why">
            <p className="why-words">
              {graph.cases_alleging} of {graph.seeds} similar past cases alleged it, against a usual rate of {percent(graph.prior)}: <b>{liftWords(graph.lift)}</b>.
            </p>
            {graph.routes.concepts.length > 0 && (
              <div className="why-concepts">
                <span className="small">Convention concepts found in the facts</span>
                <span className="cons">
                  {graph.routes.concepts.map((c) => (
                    <span key={c.id}>
                      “{c.concept}” · lift {c.lift.toFixed(1)}×
                    </span>
                  ))}
                </span>
              </div>
            )}
            {graph.routes.rules.map((rule) => (
              <div key={rule} className="note">
                <PixelIcon name="scroll" />
                {rule}
              </div>
            ))}
            <p className="engine-note">{graph.path}</p>
          </div>
        ) : (
          <p className="small">The graph did not rank this article, so there is no path to show.</p>
        )}
      </details>

      <details className="d-sec" open ref={sourcesRef}>
        <summary>
          Sources <span className="count">{sources.length}</span>
        </summary>
        {!provision.answer && <Guard {...provision.citations} />}
        <div className="srcs">
          {sources.map((s) => (
            <div key={s.n === flash.n ? `${s.n}-${flash.count}` : s.n} className={cx('src', s.n === flash.n && 'flash')} data-source={s.n}>
              {cite(s.n)}
              <div>
                <div className="src__k">{s.label}</div>
                <blockquote>{s.text}</blockquote>
                {s.kind === 'case' ? (
                  <button type="button" className="btn btn--strong btn--sm src__open" onClick={() => onOpenCase(Number(s.id.slice('case:'.length)), s.text)}>
                    Open the full facts
                  </button>
                ) : (
                  s.url && (
                    <a href={s.url} target="_blank" rel="noreferrer">
                      Read the official text
                    </a>
                  )
                )}
              </div>
            </div>
          ))}
        </div>
      </details>

      <Precedents data={provision.precedents} onOpen={onOpenCase} />

      <InForceSection inForce={provision.in_force} date={date} />

      {review ? (
        <CounselDecision question={provision.review_question} decision={decision} onDecide={onDecide} />
      ) : (
        <section className="d-sec">
          <div className="verify">
            {!decision && (
              <span className="lift">
                <button className="btn btn--primary btn--sm" type="button" onClick={() => onDecide('verified', '')}>
                  Mark verified by counsel
                </button>
              </span>
            )}
            <Stamp show={!!decision}>Verified</Stamp>
            <span className="small" role="status">
              {decision ? `${decision.by} · ${day(decision.at)}, ${clock(decision.at)} · logged to the audit trail` : 'Not yet verified. Every verification is logged.'}
            </span>
          </div>
        </section>
      )}
    </>
  )
}

function Stamp({ show, children }: { show: boolean; children: string }) {
  return (
    <span className={cx('stamp', show && 'is-on')}>
      <PixelIcon name="check" size={16} />
      {children}
    </span>
  )
}

function CounselDecision({ question, decision, onDecide }: {
  question: string | null
  decision: Decision | undefined
  onDecide: (decision: VerifyDecision, reason: string) => void
}) {
  const [reason, setReason] = useState('')
  return (
    <section className="d-sec">
      <h3>Counsel’s decision</h3>
      {question && <p className="body">{question}</p>}
      <div className="field">
        <label className="sr" htmlFor="reason">
          Reason
        </label>
        <textarea className="textarea" id="reason" style={{ minHeight: 88 }} placeholder="A short reason. It is saved to the audit trail." value={reason} onChange={(e) => setReason(e.target.value)} disabled={!!decision} />
      </div>
      <div className="verify">
        {!decision && (
          <>
            <span className="lift">
              <button className="btn btn--primary btn--sm" type="button" onClick={() => onDecide('kept', reason.trim())}>
                Keep: it applies
              </button>
            </span>
            <button className="btn btn--secondary btn--sm" type="button" onClick={() => onDecide('removed', reason.trim())}>
              Remove from answer
            </button>
          </>
        )}
        <Stamp show={!!decision}>{decision?.decision === 'removed' ? 'Removed by counsel' : 'Kept by counsel'}</Stamp>
        {decision && (
          <span className="small" role="status">
            {decision.by} · {day(decision.at)}, {clock(decision.at)} · logged to the audit trail
          </span>
        )}
      </div>
    </section>
  )
}

/** The version of a rule that holds on a day. ISO dates compare as strings. */
function versionOn(rule: DatedRule, date: string): RuleVersion | undefined {
  return rule.versions.find((v) => (!v.valid_from || v.valid_from <= date) && (!v.valid_to || date <= v.valid_to))
}

function InForceSection({ inForce, date }: { inForce: InForce; date: string }) {
  const [readOn, setReadOn] = useState(date)
  const [touched, setTouched] = useState(false)
  const dates = [...new Set([date, inForce.compare_date ?? date])].sort()
  const otherDate = dates.find((d) => d !== readOn) ?? readOn

  return (
    <section className="d-sec">
      <div className="sec-row">
        <h3 className="in-force-h">In force on {day(readOn)}</h3>
        {dates.length > 1 && (
          <Seg
            label="Read the law on"
            options={dates.map((d) => ({ value: d, label: day(d) }))}
            value={readOn}
            onChange={(d) => {
              setReadOn(d)
              setTouched(true)
            }}
          />
        )}
      </div>
      {inForce.rules.length === 0 && <p className="small">{inForce.version}. No dated rule changes this answer.</p>}
      {/* The version is known for the key date only, and not for a date before it began. */}
      {inForce.rules.length > 0 && readOn === date && date >= inForce.valid_from && (
        <p className="small">
          {inForce.version}, in force from {day(inForce.valid_from)}
          {inForce.valid_to ? ` to ${day(inForce.valid_to)}` : ''}.
        </p>
      )}
      {inForce.rules.map((rule) => {
        const current = versionOn(rule, readOn)
        if (!current) return null
        const compared = versionOn(rule, otherDate)
        const other = compared !== current ? compared : rule.versions.find((v) => v !== current)
        const later = !!other?.valid_from && other.valid_from > readOn
        return (
          <div key={rule.id} className="force">
            <div className="now">
              <span className="lbl">
                {rule.label}, {rule.provision}
              </span>
              <span>
                <b key={readOn} className={touched ? 'flip' : undefined}>
                  {current.value}
                </b>
                <span className="u">{rule.unit}</span>
              </span>
              <span className="small">{current.note}</span>
            </div>
            {other && (
              <div className="then">
                <span className="lbl">{later ? 'Changed later' : `Before ${current.valid_from ? day(current.valid_from) : ''}`}</span>
                <span>
                  <b>{other.value}</b>
                  <span className="u">{rule.unit}</span>
                </span>
                <span className="small">{other.summary}</span>
              </div>
            )}
          </div>
        )
      })}
      {inForce.rules.length > 0 && <p className="small">{inForce.notes}</p>}
    </section>
  )
}
