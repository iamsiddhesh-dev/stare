import type { Precedent, Precedents as Data } from '../../api/types'
import { Badge } from '../../components/ui'
import { CASE_NOTE } from './shared'

/** Similar past cases that alleged the article: those it helped, and those it did not. */
export function Precedents({ data, onOpen }: { data: Data; onOpen: (number: number) => void }) {
  const shown = data.supports.length + data.against.length
  const alleging = data.supports_total + data.against_total

  const column = (title: string, note: string, colour: string, rows: Precedent[], total: number) => (
    <div className="prec__col">
      <div className="prec__h">
        <i style={{ background: colour }} />
        {title} <small>{note}</small>
      </div>
      {rows.map((p) => (
        <div key={p.id} className="prow">
          <p>{p.excerpt}</p>
          <span className="prow__meta">
            <span className="mono">LexGLUE #{p.number}</span>
            {p.violation ? <Badge tone="ok">Violation found</Badge> : <Badge tone="bad">No violation</Badge>}
            <span>similarity {p.similarity.toFixed(2)}</span>
          </span>
          <button type="button" className="link" aria-label={`Open past case ${p.number}`} onClick={() => onOpen(p.number)}>
            Open
          </button>
        </div>
      ))}
      {!rows.length && <p className="small">None among the {data.seeds} most similar cases.</p>}
      {total > rows.length && (
        <p className="small">
          The closest {rows.length} of {total}.
        </p>
      )}
    </div>
  )

  return (
    <details className="d-sec" open>
      <summary>
        Precedents for and against <span className="count">{shown}</span>
      </summary>
      {shown > 0 && <p className="small">{CASE_NOTE}</p>}
      <div className="prec">
        {column('Supports you', 'alleged, and the Court found a violation', 'var(--color-green-3)', data.supports, data.supports_total)}
        {column('May be used against you', 'alleged, but no violation found', 'var(--color-bad)', data.against, data.against_total)}
      </div>
      <details className="prec__q">
        <summary>How these were found</summary>
        <p className="small">
          {alleging} of the {data.seeds} most similar past cases alleged this article; a violation was found in {data.supports_total}. Read from the graph’s ALLEGES and VIOLATES edges:
        </p>
        <code>{data.query}</code>
      </details>
    </details>
  )
}
