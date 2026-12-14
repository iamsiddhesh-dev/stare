import { api } from '../../api'
import { Drawer, LoadError, Loading } from '../../components/ui'
import { articleName } from '../../lib/format'
import { useAsync } from '../../lib/hooks'
import { CASE_NOTE } from './shared'

/** The full facts of one past case, so a citation can be read in place. */
export function CaseDrawer({ number, onClose }: { number: number | null; onClose: () => void }) {
  return (
    <Drawer open={number !== null} title={number === null ? 'Past case' : `LexGLUE #${number}`} onClose={onClose}>
      {number !== null && <CaseBody number={number} />}
    </Drawer>
  )
}

function CaseBody({ number }: { number: number }) {
  const { data, error, reload } = useAsync(() => api.getCase(number), String(number))
  const list = (ids: string[]) => (ids.length ? ids.map(articleName).join(', ') : 'none')
  return (
    <div className="drawer__b case">
      {error && <LoadError error={error} retry={reload} />}
      {!data && !error && <Loading what="the case" />}
      {data && (
        <>
          <p className="small">{CASE_NOTE}</p>
          <p className="small">
            Alleged: {list(data.alleged)}. Violation found: {list(data.violated)}.
          </p>
          {data.facts.map((paragraph, i) => (
            <p key={i} className="case__p">
              {paragraph}
            </p>
          ))}
          <p className="small">{data.source}.</p>
        </>
      )}
    </div>
  )
}
