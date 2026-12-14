import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { Link } from 'react-router-dom'
import { api } from '../../api'
import type { AnalyzeRequest, AnalyzeResponse, Provision, VerifyDecision } from '../../api/types'
import { CopyIcon } from '../../components/art'
import { Badge, Drawer } from '../../components/ui'
import { articleName, cx, day } from '../../lib/format'
import { prefersReducedMotion } from '../../lib/hooks'
import { CaseDrawer } from './CaseDrawer'
import { Cited } from './Citations'
import { Detail, type Decision, type DetailHandle } from './Detail'
import { Evidence } from './Evidence'
import { PackNotice } from './PackNotice'
import { Summary } from './Summary'
import { CASE_NOTE, FACTS_LIMIT, KEY_DATE_HINT, MIN_KEY_DATE, PACKS, headline, modelFoundNothing, packName, resemblesNothing, shortTitle } from './shared'

const USER = 'A. Novak'

/** The answer with its citations, as plain text for a brief or an email. */
function citedText(result: AnalyzeResponse, provisions: Provision[]): string {
  const parts = provisions.map((p) => {
    const state = p.status === 'likely' ? 'likely applies' : 'needs review'
    return [`${articleName(p.id)}: ${p.title} (${state}, ${p.confidence} support)`, p.answer ?? p.graph?.path ?? ''].join('\n')
  })
  // one source can back several provisions: list it once, in citation order
  const byNumber = new Map(provisions.flatMap((p) => p.sources).map((s) => [s.n, s]))
  const sources = [...byNumber.values()].sort((a, b) => a.n - b.n).map((s) => `[${s.n}] ${s.label}: ${s.text}`)
  const summary = result.summary?.text ? ['Summary', result.summary.text] : []
  const others = result.out_of_scope.map((p) => `Not ranked, check by hand: ${articleName(p.id)}, ${p.title}. ${p.note}`)
  return [`Stare analysis of the matter, key date ${day(result.date)} (${packName(result.pack)})`, ...parts, ...summary, ...others, 'Sources', ...sources, `LexGLUE numbers: ${CASE_NOTE}`].join('\n\n')
}

export function Result({ result, reviewFirst, onRerun, onNew }: {
  result: AnalyzeResponse
  reviewFirst: boolean
  onRerun: (request: AnalyzeRequest) => void
  onNew: () => void
}) {
  const { provisions, out_of_scope } = result
  const first = (reviewFirst && provisions.find((p) => p.status === 'needs_review')) || provisions[0]
  const [selected, setSelected] = useState(first?.id)
  const [decisions, setDecisions] = useState<Record<string, Decision>>({})
  const [drawer, setDrawer] = useState(false)
  const [edit, setEdit] = useState<AnalyzeRequest>({ facts: result.facts, date: result.date, pack: result.pack })
  const [copied, setCopied] = useState<string | null>(null)
  const [matterId, setMatterId] = useState(result.matter_id)
  const [saving, setSaving] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const detail = useRef<HTMLElement>(null)
  const handle = useRef<DetailHandle>(null)
  const [openCase, setOpenCase] = useState<{ number: number; quote: string } | null>(null)
  const showCase = (number: number, quote: string) => setOpenCase({ number, quote })

  const provision = provisions.find((p) => p.id === selected)
  const unlike = resemblesNothing(result)
  const nothing = !unlike && modelFoundNothing(result)
  const kept = provisions.filter((p) => decisions[p.id]?.decision !== 'removed')

  const select = (id: string) => {
    setSelected(id)
    // A newly picked article is read from its start. Beside the list that is the top of the page;
    // on a narrow screen the list sits above the article, so it is the article's own top.
    const behavior = prefersReducedMotion() ? 'instant' : 'smooth'
    if (window.innerWidth < 1000) detail.current?.scrollIntoView({ behavior, block: 'start' })
    else window.scrollTo({ top: 0, behavior })
  }

  // A number in the summary may belong to another provision: switch to it, then open the source.
  const jump = (n: number) => {
    const holds = (p: Provision) => p.sources.some((s) => s.n === n)
    const target = provision && holds(provision) ? provision : provisions.find(holds)
    if (!target) return
    flushSync(() => setSelected(target.id))
    handle.current?.open(n)
  }

  const decide = async (id: string, decision: VerifyDecision, reason: string) => {
    setProblem(null)
    try {
      const event = await api.verify(result.run_id, { provision_id: id, decision, reason: reason || undefined, by: USER })
      setDecisions((d) => ({ ...d, [id]: { decision, at: event.at, by: event.by } }))
    } catch {
      setProblem('The decision could not be saved. Try again.')
    }
  }

  const copy = async () => {
    const numbers = kept.flatMap((p) => p.sources.map((s) => s.n))
    try {
      await navigator.clipboard.writeText(citedText(result, kept))
      setCopied(numbers.length ? `Copied, with sources [${Math.min(...numbers)}]–[${Math.max(...numbers)}]` : 'Copied')
    } catch {
      setCopied('Copy was blocked by the browser')
    }
    setTimeout(() => setCopied(null), 2000)
  }

  const save = async () => {
    setSaving(true)
    setProblem(null)
    try {
      // a title a list can be read by; counsel renames it on the matter page
      const main = provisions.find((p) => p.status === 'likely') ?? provisions[0]
      const title = `${main ? shortTitle(main.title).replace(/ \(.*\)$/, '') : 'New matter'}, ${day(result.date)}`
      const matter = await api.createMatter({ title, facts: result.facts, relevant_date: result.date, pack: result.pack, run_id: result.run_id })
      setMatterId(matter.id)
    } catch {
      setProblem('The matter could not be saved. Try again.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="v" aria-label="Result">
      <div className="mbar">
        <div className="wrap mbar__in" style={{ maxWidth: 'none' }}>
          <div className="mbar__facts">
            <b>Facts</b>
            <span>{result.facts}</span>
          </div>
          <div className="mbar__end">
            <span className="chip">{day(result.date)}</span>
            <span className="chip">{packName(result.pack)}</span>
            <button className="btn btn--secondary btn--sm" type="button" onClick={() => setDrawer(true)}>
              Edit facts
            </button>
            <button className="btn btn--secondary btn--sm" type="button" onClick={onNew}>
              New analysis
            </button>
          </div>
        </div>
      </div>

      <div className="wrap res" style={{ maxWidth: 1320 }}>
        <aside className="res__side" aria-label="Provisions">
          <h1>{unlike ? 'These facts resemble no past case.' : nothing ? 'No complaint found in these facts.' : headline(kept)}</h1>
          {(unlike || nothing) && (
            <div className="review" role="status">
              {unlike
                ? 'Treat the list below with care: its numbers come from unrelated cases. Write the facts in English: what happened, when and to whom.'
                : 'The model found none. The articles below are only what similar past cases point to. For a real matter, say what happened, who did it and when.'}
            </div>
          )}
          <div className="plist" role="tablist" aria-label="Provisions, ranked">
            {provisions.map((p) => (
              <button key={p.id} type="button" className="pitem" role="tab" aria-selected={selected === p.id} onClick={() => select(p.id)}>
                <b>{articleName(p.id)}</b>
                {decisions[p.id]?.decision === 'removed' ? (
                  <Badge tone="muted">Removed</Badge>
                ) : p.status === 'likely' ? (
                  <Badge tone="ok">Likely</Badge>
                ) : (
                  <Badge tone="warn">Review</Badge>
                )}
                <small>
                  {shortTitle(p.title)} · {p.confidence}
                </small>
              </button>
            ))}
          </div>
          {out_of_scope.length > 0 && (
            <details className="also">
              <summary>Also check by hand: {out_of_scope.map((p) => articleName(p.id)).join(', ')}</summary>
              <p>Stare ranks ten rights. The facts may raise others too; for those it has no path or past cases.</p>
              {out_of_scope.map((p) => (
                <p key={p.id}>
                  <b>{p.title}.</b>{' '}
                  <Cited
                    text={p.note}
                    cite={(n) => (
                      <button type="button" className="cite" aria-label={`Source ${n}`} onClick={() => jump(n)}>
                        {n}
                      </button>
                    )}
                  />
                </p>
              ))}
            </details>
          )}
          <div className="side-actions">
            <span className="lift">
              <button className="btn btn--primary btn--sm" type="button" onClick={() => void copy()}>
                <CopyIcon />
                {copied ?? 'Copy with citations'}
              </button>
            </span>
            {matterId ? (
              <Link className="btn btn--strong btn--sm" to={`/app/matters/${matterId}`}>
                Open matter
              </Link>
            ) : (
              <button className="btn btn--strong btn--sm" type="button" disabled={saving} onClick={() => void save()}>
                {saving ? 'Saving…' : 'Save to matter'}
              </button>
            )}
          </div>
          {!matterId && <p className="small">Saved matters are visible to anyone using this demo.</p>}
          {problem && (
            <p className="small problem" role="alert">
              {problem}
            </p>
          )}
          <p className="small meta">
            {result.model ?? 'Graph only, no language model'} · graph snapshot {day(result.graph_snapshot)} · {result.evidence_table[0]?.seeds ?? 50} similar cases read.
            {matterId && (
              <>
                {' '}
                <Link to={`/app/matters/${matterId}`}>Audit trail</Link>
              </>
            )}
          </p>
          {result.sample && <p className="small sample">Sample answer: this build is not connected to the engine yet, so it does not read your facts.</p>}
        </aside>
        <article className="detail" ref={detail} role="tabpanel">
          {provision ? (
            <Detail key={provision.id} ref={handle} provision={provision} date={result.date} decision={decisions[provision.id]} onDecide={(decision, reason) => void decide(provision.id, decision, reason)} onOpenCase={showCase} />
          ) : (
            <div className="out">No provision in this pack is supported by the facts. Add dates, detention periods and decisions, then analyze again.</div>
          )}
        </article>
      </div>

      {/* a paragraph about provisions nobody alleged would only mislead */}
      {result.summary && !unlike && !nothing && (
        <Summary
          summary={result.summary}
          onCopyAll={() => void copy()}
          copyAllLabel={copied ?? 'Copy with citations'}
          sources={new Set(result.summary.text?.match(/\[[\d,\s]+\]/g)?.join().match(/\d+/g)).size}
          cite={(n) => (
            <button type="button" className="cite" aria-label={`Source ${n}`} onClick={() => jump(n)}>
              {n}
            </button>
          )}
        />
      )}

      <Evidence rows={result.evidence_table} selected={selected} />

      <p className="wrap fine" style={{ maxWidth: 1320 }}>
        Stare is a research tool, not legal advice. Past cases are from the LexGLUE ECtHR dataset (CC BY 4.0).
      </p>

      <CaseDrawer open={openCase} onClose={() => setOpenCase(null)} />

      <Drawer open={drawer} title="Edit the matter" kicker="Analysis" onClose={() => setDrawer(false)}>
        <form
          className="drawer__b"
          onSubmit={(e) => {
            e.preventDefault()
            setDrawer(false)
            onRerun(edit)
          }}
        >
          <div className="field">
            <label htmlFor="d-facts">Facts of the matter</label>
            <textarea className="textarea" id="d-facts" required maxLength={FACTS_LIMIT} value={edit.facts} onChange={(e) => setEdit({ ...edit, facts: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="d-date">Key date</label>
            <input className="input" id="d-date" type="date" required min={MIN_KEY_DATE} value={edit.date} onChange={(e) => setEdit({ ...edit, date: e.target.value })} />
            <span className="hint">{KEY_DATE_HINT}</span>
          </div>
          <div className="field">
            <label htmlFor="d-pack">Law pack</label>
            <select className="select" id="d-pack" value={edit.pack} onChange={(e) => setEdit({ ...edit, pack: e.target.value as AnalyzeRequest['pack'] })}>
              {PACKS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>
          {edit.pack !== 'echr' && <PackNotice className="hint" />}
          <div className={cx('flex gap-2.5')}>
            <span className="lift">
              <button className="btn btn--primary" type="submit" disabled={edit.pack !== 'echr'}>
                Analyze again
              </button>
            </span>
            <button className="btn btn--ghost" type="button" onClick={() => setDrawer(false)}>
              Cancel
            </button>
          </div>
        </form>
      </Drawer>
    </section>
  )
}
