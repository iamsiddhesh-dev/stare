import { Fragment, type ReactNode } from 'react'
import type { HiddenCitation } from '../../api/types'
import { PixelIcon } from '../../components/art'
import { cx } from '../../lib/format'

// `[3]`, and `[6, 9]` when the model puts two sources in one pair of brackets
const MARKER = /(\[\s*\d+(?:\s*,\s*\d+)*\s*\])/

/** Text with its `[n]` markers turned into citation buttons. */
export function Cited({ text, cite }: { text: string; cite: (n: number) => ReactNode }) {
  return text.split(MARKER).map((part, i) => (
    <Fragment key={i}>
      {MARKER.test(part) ? part.match(/\d+/g)!.map((n) => <Fragment key={n}>{cite(Number(n))}</Fragment>) : part}
    </Fragment>
  ))
}

/** The citation guarantee: what was verified, and what was taken out because it did not resolve. */
export function Guard({ verified, hidden }: { verified: number; hidden: HiddenCitation[] }) {
  const n = hidden.length
  return (
    <div className={cx('guard', n > 0 && 'guard--flag')} role="status">
      <PixelIcon name={n ? 'warning' : 'check'} size={16} />
      {n === 0 ? (
        <span className="guard__t">
          <b>All {verified} citations verified:</b> every source resolves to a real document.
        </span>
      ) : (
        <>
          <span className="guard__t">
            <b>
              {verified} of {verified + n} citations verified.
            </b>{' '}
            {n === 1 ? 'One did not resolve to a real document and was hidden.' : `${n} did not resolve to a real document and were hidden.`}
          </span>
          <details>
            <summary>See what was hidden</summary>
            <div className="flagbox">
              {hidden.map((h, i) => (
                <p key={i}>
                  The model wrote <code>{h.ref}</code>: {h.reason}. Stare removed it instead of showing it.
                </p>
              ))}
            </div>
          </details>
        </>
      )}
    </div>
  )
}
