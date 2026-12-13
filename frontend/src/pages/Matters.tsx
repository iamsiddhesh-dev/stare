import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import type { MatterStats, MatterStatus, MatterSummary } from '../api/types'
import { Header } from '../components/chrome'
import { CountUp, LoadError, Loading, Reveal } from '../components/ui'
import { cx, paddedDay } from '../lib/format'
import { useAsync, useTitle } from '../lib/hooks'

const STATUS_DOT: Record<MatterStatus, string> = {
  'Drafting application': 'draft',
  Filed: 'filed',
  'Awaiting judgment': 'wait',
  Intake: 'intake',
}
const STATUSES = Object.keys(STATUS_DOT) as MatterStatus[]

const STATS: { key: keyof MatterStats; label: string; warn?: boolean }[] = [
  { key: 'open', label: 'Open matters' },
  { key: 'with_law_changes', label: 'With law changes', warn: true },
  { key: 'awaiting_review', label: 'Awaiting review' },
  { key: 'hearings_60d', label: 'Hearings in 60 days' },
]

export default function Matters() {
  useTitle('Matters · Stare')
  const { data, error, reload } = useAsync(() => api.listMatters(), 'matters')
  return (
    <div className="pg-matters">
      <Header variant="app" />
      <main id="main" className="wrap page">
        <div className="page-h">
          <div>
            <h1 className="h1">Matters</h1>
            <p className="body">Every matter keeps its analyses, notes and an audit trail, and Law Watch flags changes to the law it relies on.</p>
          </div>
          <span className="lift">
            <Link className="btn btn--primary" to="/app/analyze">
              New matter
            </Link>
          </span>
        </div>
        {error && <LoadError error={error} retry={reload} />}
        {!data && !error && <Loading what="your matters" />}
        {data && <List matters={data.matters} stats={data.stats} />}
      </main>
    </div>
  )
}

function List({ matters, stats }: { matters: MatterSummary[]; stats: MatterStats }) {
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const [assignee, setAssignee] = useState('')
  const [changedOnly, setChangedOnly] = useState(false)
  const navigate = useNavigate()

  const assignees = [...new Set(matters.map((m) => m.assignee))].sort()
  const needle = query.trim().toLowerCase()
  const shown = matters.filter(
    (m) =>
      (!needle || `${m.title} ${m.facts_excerpt}`.toLowerCase().includes(needle)) &&
      (!status || m.status === status) &&
      (!assignee || m.assignee === assignee) &&
      (!changedOnly || m.law_changes > 0),
  )

  return (
    <>
      <Reveal className="stats">
        {STATS.map((s) => (
          <div key={s.key}>
            <span>{s.label}</span>
            <CountUp as="b" to={stats[s.key]} style={s.warn ? { color: 'var(--color-warn)' } : undefined} />
          </div>
        ))}
      </Reveal>

      <div className="tools" role="search">
        <div className="search">
          <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <circle cx="7" cy="7" r="4.5" />
            <path d="M10.5 10.5 14 14" />
          </svg>
          <label className="sr" htmlFor="q">
            Search matters
          </label>
          <input className="input" id="q" placeholder="Search by title or facts" value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <label className="sr" htmlFor="f-status">
          Status
        </label>
        <select className="select" id="f-status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <label className="sr" htmlFor="f-assignee">
          Assignee
        </label>
        <select className="select" id="f-assignee" value={assignee} onChange={(e) => setAssignee(e.target.value)}>
          <option value="">Anyone</option>
          {assignees.map((a) => (
            <option key={a}>{a}</option>
          ))}
        </select>
        <button className="toggle" type="button" aria-pressed={changedOnly} onClick={() => setChangedOnly(!changedOnly)}>
          <i />
          Law changes only
        </button>
      </div>

      <Reveal className="tablebox">
        <table className="t">
          <thead>
            <tr>
              <th scope="col" style={{ width: '26%' }}>Matter</th>
              <th scope="col" style={{ width: '8%' }}>Forum</th>
              <th scope="col" style={{ width: '11%' }}>Relevant date</th>
              <th scope="col" style={{ width: '11%' }}>Opened</th>
              <th scope="col" style={{ width: '9%' }}>Assignee</th>
              <th scope="col" style={{ width: '14%' }}>Status</th>
              <th scope="col" style={{ width: '10%' }}>Next hearing</th>
              <th scope="col" style={{ width: '11%' }}>Law Watch</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((m) => (
              // The title link is the keyboard way in; the row click is a convenience.
              <tr key={m.id} onClick={() => navigate(`/app/matters/${m.id}`)}>
                <th scope="row">
                  <Link className="m" to={`/app/matters/${m.id}`} onClick={(e) => e.stopPropagation()}>
                    {m.title}
                  </Link>
                  {m.pack !== 'echr' && <span className="badge badge--muted" style={{ marginLeft: 6 }}>Preview pack</span>}
                </th>
                <td data-l="Forum">{m.forum}</td>
                <td data-l="Relevant date" className="d">{paddedDay(m.relevant_date)}</td>
                <td data-l="Opened" className="d">{paddedDay(m.opened)}</td>
                <td data-l="Assignee">{m.assignee}</td>
                <td data-l="Status">
                  <span className={`status status--${STATUS_DOT[m.status]}`}>
                    <i />
                    {m.status}
                  </span>
                </td>
                <td data-l="Next hearing" className={cx('d', !m.next_hearing && 'x')}>
                  {m.next_hearing ? paddedDay(m.next_hearing) : 'None set'}
                </td>
                <td className="lw">
                  {m.law_changes ? (
                    <span className="badge badge--warn">
                      <i />
                      {m.law_changes} change{m.law_changes > 1 ? 's' : ''} since opened
                    </span>
                  ) : (
                    <span className="x">No changes</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!shown.length && (
          <p className="body empty" role="status">
            No matter matches these filters.
          </p>
        )}
      </Reveal>
      <p className="small">Sample matters for the demo. Law Watch compares each matter’s provisions with the law pack’s change log from the day the matter was opened.</p>
    </>
  )
}
