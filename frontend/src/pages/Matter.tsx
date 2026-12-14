import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import type { LawChange, LawWatchResponse, MatterDetail, MatterPatch, MatterStatus } from '../api/types'
import { PixelIcon } from '../components/art'
import { Header } from '../components/chrome'
import { Badge, Drawer, LoadError, Loading, Reveal } from '../components/ui'
import { clock, day, paddedDay, sourceName } from '../lib/format'
import { useAsync, useTitle } from '../lib/hooks'

const STATUSES: MatterStatus[] = ['Intake', 'Drafting application', 'Filed', 'Awaiting judgment']

export default function Matter() {
  const { id = '' } = useParams()
  const matter = useAsync(() => api.getMatter(id), id)
  const watch = useAsync(() => api.lawWatch(id), id)
  useTitle(matter.data ? `${matter.data.title} · Stare` : 'Matter · Stare')

  return (
    <div className="pg-matter">
      <Header variant="app" />
      <main id="main" className="wrap page">
        <nav className="crumb" aria-label="Breadcrumb">
          <Link to="/app">Matters</Link> / {matter.data?.title ?? '…'}
        </nav>
        {matter.error && <LoadError error={matter.error} retry={matter.reload} />}
        {!matter.data && !matter.error && <Loading what="the matter" />}
        {matter.data && <Page key={matter.data.id} matter={matter.data} watch={watch.data} watchFailed={!!watch.error} onChange={matter.set} />}
      </main>
    </div>
  )
}

function Page({ matter, watch, watchFailed, onChange }: {
  matter: MatterDetail
  watch: LawWatchResponse | null
  watchFailed: boolean
  onChange: (matter: MatterDetail) => void
}) {
  const [editing, setEditing] = useState(false)
  const [note, setNote] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const latest = matter.analyses.find((a) => !a.superseded)

  const addNote = async () => {
    if (!note.trim()) return
    setProblem(null)
    try {
      const saved = await api.addNote(matter.id, { by: 'A. Novak', text: note.trim() })
      onChange({ ...matter, notes: [...matter.notes, saved] })
      setNote('')
    } catch {
      setProblem('The note could not be saved. Try again.')
    }
  }

  return (
    <>
      <div className="top">
        <h1 className="h1">{matter.title}</h1>
        <div className="flex flex-wrap gap-2.5">
          <span className="lift">
            <Link className="btn btn--primary btn--sm" to={latest ? `/app/analyze?run=${latest.run_id}` : '/app/analyze'}>
              {latest ? 'Open latest analysis' : 'Start an analysis'}
            </Link>
          </span>
          <button className="btn btn--secondary btn--sm" type="button" onClick={() => setEditing(true)}>
            Edit details
          </button>
        </div>
      </div>

      <dl className="meta">
        <div><dt>Forum</dt><dd>{matter.forum}</dd></div>
        <div><dt>Key date</dt><dd>{paddedDay(matter.relevant_date)}</dd></div>
        <div><dt>Opened</dt><dd>{paddedDay(matter.opened)}</dd></div>
        <div><dt>Assignee</dt><dd>{matter.assignee}</dd></div>
        <div><dt>Status</dt><dd>{matter.status}</dd></div>
        <div>
          <dt>Next hearing</dt>
          <dd className={matter.next_hearing ? undefined : 'none'}>{matter.next_hearing ? paddedDay(matter.next_hearing) : 'None set'}</dd>
        </div>
      </dl>

      <div className="layout">
        <div className="col">
          <Reveal as="section">
            <div className="sh"><h2>Facts</h2></div>
            <div className="box">
              <p className="facts">{matter.facts}</p>
            </div>
          </Reveal>

          <Reveal as="section">
            <div className="sh">
              <h2>Analyses</h2>
              {matter.analyses.length > 0 && <span className="small">newest first</span>}
            </div>
            {!matter.analyses.length && <p className="small">No analysis saved yet. Run one and save it to this matter.</p>}
            {matter.analyses.map((a) => (
              <Link key={a.run_id} className="an" to={`/app/analyze?run=${a.run_id}`}>
                <span className="an__n" style={a.superseded ? { color: 'var(--color-ink-3)' } : undefined}>
                  {String(a.number).padStart(2, '0')}
                </span>
                <span className="an__c">
                  {a.chips.map((chip) => (
                    <Badge key={chip.label} tone={chip.tone}>
                      {chip.label}
                    </Badge>
                  ))}
                </span>
                <span className="an__d">
                  {day(a.created_at)}
                  {a.superseded && (
                    <>
                      <br />
                      superseded
                    </>
                  )}
                </span>
              </Link>
            ))}
          </Reveal>

          <Reveal as="section">
            <div className="sh"><h2>Notes</h2></div>
            {matter.notes.map((n) => (
              <div key={n.id} className="box note-b">
                <span>
                  {n.by} · {day(n.at)}, {clock(n.at)}
                </span>
                <p>{n.text}</p>
              </div>
            ))}
            <form
              className="add"
              onSubmit={(e) => {
                e.preventDefault()
                void addNote()
              }}
            >
              <label className="sr" htmlFor="new-note">
                Add a note
              </label>
              <input className="input" id="new-note" placeholder="Add a note for the team" value={note} onChange={(e) => setNote(e.target.value)} />
              <button className="btn btn--secondary" type="submit">
                Add
              </button>
            </form>
            {problem && (
              <p className="small problem" role="alert">
                {problem}
              </p>
            )}
          </Reveal>

          <Reveal as="section">
            <div className="sh">
              <h2>Audit trail</h2>
              <span className="small">every answer and decision, with what it was built from</span>
            </div>
            {matter.audit.length ? (
              <div className="tbox">
                <table className="t">
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: '16%' }}>When</th>
                      <th scope="col" style={{ width: '28%' }}>Event</th>
                      <th scope="col" style={{ width: '22%' }}>Model and graph</th>
                      <th scope="col" style={{ width: '22%' }}>Sources used</th>
                      <th scope="col" style={{ width: '12%' }}>By</th>
                    </tr>
                  </thead>
                  <tbody>
                    {matter.audit.map((event) => (
                      <tr key={event.id}>
                        <td className="d" data-l="When">
                          {day(event.at)}
                          <br />
                          <span className="s">{clock(event.at)}</span>
                        </td>
                        <td data-l="Event">
                          {event.event}
                          {event.detail && (
                            <>
                              <br />
                              <span className="s">{event.detail}</span>
                            </>
                          )}
                        </td>
                        <td data-l="Model and graph" className={event.built_with_detail ? undefined : 's'}>
                          {event.built_with}
                          {event.built_with_detail && (
                            <>
                              <br />
                              <span className="s">{event.built_with_detail}</span>
                            </>
                          )}
                        </td>
                        <td className="ids" data-l="Sources used">{event.sources.map(sourceName).join(', ')}</td>
                        <td data-l="By" className={event.by === 'Stare' ? 's' : undefined}>{event.by}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="small">Nothing logged yet.</p>
            )}
          </Reveal>
        </div>

        <Reveal as="aside" className="watch" aria-label="Law Watch">
          <h2>
            <PixelIcon name="clock" size={24} />
            Law Watch
          </h2>
          <p className="watch__lead">Changes to the rules this matter relies on.</p>
          {!watch && <p className="watch__lead">{watchFailed ? 'The change log could not be loaded. Reload the page to try again.' : 'Loading changes…'}</p>}
          {watch && (
            <>
              <span className="grp">Since the matter was opened</span>
              {watch.since_opened.length ? <Changes changes={watch.since_opened} hot /> : <p className="watch__lead">No changes.</p>}
              {watch.earlier.length > 0 && (
                <>
                  <span className="grp">Earlier, for context</span>
                  <Changes changes={watch.earlier} />
                </>
              )}
            </>
          )}
          <p className="watch__foot">From the {matter.pack === 'echr' ? 'ECHR' : 'preview'} pack’s change log.</p>
        </Reveal>
      </div>

      <Drawer open={editing} title="Edit details" kicker="Matter" onClose={() => setEditing(false)}>
        <EditForm
          matter={matter}
          onCancel={() => setEditing(false)}
          onSave={async (patch) => {
            onChange(await api.updateMatter(matter.id, patch))
            setEditing(false)
          }}
        />
      </Drawer>
    </>
  )
}

function Changes({ changes, hot }: { changes: LawChange[]; hot?: boolean }) {
  return (
    <ol className="tl">
      {changes.map((c) => (
        <li key={c.date + c.title} className={hot ? 'hot' : undefined}>
          <time dateTime={c.date}>
            {day(c.date)} · {c.provision}
          </time>
          <h3>{c.title}</h3>
          {c.text && <p>{c.text}</p>}
          {c.affects && (
            <>
              <span className="affects">Affects this matter</span>
              <br />
            </>
          )}
          <a href={c.source_url} target="_blank" rel="noreferrer">
            {c.source_label}
          </a>
        </li>
      ))}
    </ol>
  )
}

function EditForm({ matter, onSave, onCancel }: {
  matter: MatterDetail
  onSave: (patch: MatterPatch) => Promise<void>
  onCancel: () => void
}) {
  const [patch, setPatch] = useState({
    title: matter.title,
    status: matter.status,
    assignee: matter.assignee,
    next_hearing: matter.next_hearing ?? '',
  })
  const [failed, setFailed] = useState(false)
  return (
    <form
      className="drawer__b"
      onSubmit={(e) => {
        e.preventDefault()
        setFailed(false)
        onSave({ ...patch, next_hearing: patch.next_hearing || null }).catch(() => setFailed(true))
      }}
    >
      <div className="field">
        <label htmlFor="m-title">Title</label>
        <input className="input" id="m-title" required value={patch.title} onChange={(e) => setPatch({ ...patch, title: e.target.value })} />
      </div>
      <div className="field">
        <label htmlFor="m-status">Status</label>
        <select className="select" id="m-status" value={patch.status} onChange={(e) => setPatch({ ...patch, status: e.target.value as MatterStatus })}>
          {STATUSES.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="m-assignee">Assignee</label>
        <input className="input" id="m-assignee" required value={patch.assignee} onChange={(e) => setPatch({ ...patch, assignee: e.target.value })} />
      </div>
      <div className="field">
        <label htmlFor="m-hearing">Next hearing</label>
        <input className="input" id="m-hearing" type="date" value={patch.next_hearing} onChange={(e) => setPatch({ ...patch, next_hearing: e.target.value })} />
      </div>
      {failed && (
        <p className="small problem" role="alert">
          The changes could not be saved. Try again.
        </p>
      )}
      <div className="flex gap-2.5">
        <span className="lift">
          <button className="btn btn--primary" type="submit">
            Save
          </button>
        </span>
        <button className="btn btn--ghost" type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}
