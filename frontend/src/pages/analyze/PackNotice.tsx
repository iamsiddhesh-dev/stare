import { Link } from 'react-router-dom'
import { cx } from '../../lib/format'

/** The India pack maps section numbers and cannot analyse facts: say so before the click. */
export function PackNotice({ className }: { className: string }) {
  return (
    <p className={cx(className, 'pack-note')} role="status">
      <b>Preview pack:</b> it maps IPC sections to BNS by date and does not analyse facts yet. <Link to="/app/packs#map">See the mapping</Link>
    </p>
  )
}
