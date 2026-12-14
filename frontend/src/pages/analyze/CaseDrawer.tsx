import { useEffect, useRef } from 'react'
import { api } from '../../api'
import { Badge, Drawer, LoadError, Loading } from '../../components/ui'
import { articleName } from '../../lib/format'
import { useAsync } from '../../lib/hooks'
import { CASE_NOTE } from './shared'

/** A quote or a paragraph as plain words, so that one can be found inside the other. */
const words = (text: string) => text.replace(/[“”]/g, '').replace(/…/g, '').replace(/\s+/g, ' ').trim()

/** The full facts of one past case, so a citation can be read in place. */
export function CaseDrawer({ open, onClose }: { open: { number: number; quote: string } | null; onClose: () => void }) {
  return (
    <Drawer open={open !== null} title={open === null ? 'Past case' : `LexGLUE #${open.number}`} kicker="Past case" onClose={onClose}>
      {open !== null && <CaseBody number={open.number} quote={open.quote} />}
    </Drawer>
  )
}

function CaseBody({ number, quote }: { number: number; quote: string }) {
  const { data, error, reload } = useAsync(() => api.getCase(number), String(number))
  const quoted = useRef<HTMLLIElement>(null)
  // The quote may be cut short, so its opening words are enough to find the paragraph.
  const start = words(quote).slice(0, 80)
  const hit = data && start.length > 20 ? data.facts.findIndex((p) => words(p).includes(start)) : -1

  useEffect(() => {
    quoted.current?.scrollIntoView({ block: 'center' })
  }, [hit])

  return (
    <div className="drawer__b">
      {error && <LoadError error={error} retry={reload} />}
      {!data && !error && <Loading what="the case" />}
      {data && (
        <>
          <div className="case__out">
            <Articles label="Alleged by the applicant" ids={data.alleged} tone="muted" />
            <Articles label="Court found a violation" ids={data.violated} tone="ok" />
          </div>
          <p className="small">{CASE_NOTE}</p>
          <ol className="case__facts">
            {data.facts.map((paragraph, i) => {
              // keep the court's own paragraph number where it has one
              const numbered = /^\s*(\d+)\.\s+/.exec(paragraph)
              return (
                <li key={i} ref={i === hit ? quoted : undefined} className={i === hit ? 'is-quoted' : undefined}>
                  <i aria-hidden="true">{numbered ? numbered[1] : i + 1}</i>
                  <p>
                    {i === hit && <span className="case__q">Quoted in this answer</span>}
                    {numbered ? paragraph.slice(numbered[0].length) : paragraph}
                  </p>
                </li>
              )
            })}
          </ol>
          <p className="small">{data.source}.</p>
        </>
      )}
    </div>
  )
}

function Articles({ label, ids, tone }: { label: string; ids: string[]; tone: 'ok' | 'muted' }) {
  return (
    <div>
      <span className="case__lbl">{label}</span>
      <span className="case__tags">
        {ids.map((id) => (
          <Badge key={id} tone={tone}>
            {articleName(id)}
          </Badge>
        ))}
        {!ids.length && <Badge tone="muted">None</Badge>}
      </span>
    </div>
  )
}
