import { useState, type ReactNode } from 'react'
import type { MatterSummaryText } from '../../api/types'
import { Cited, Guard } from './Citations'

/** One paragraph about the whole matter, under the provisions. */
export function Summary({ summary, cite, sources }: {
  summary: MatterSummaryText
  cite: (n: number) => ReactNode
  /** How many different sources the paragraph cites. */
  sources: number
}) {
  const [copied, setCopied] = useState<string | null>(null)
  const { text, hidden } = summary

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text ?? '')
      setCopied('Copied with [n] markers')
    } catch {
      setCopied('Select and copy')
    }
    setTimeout(() => setCopied(null), 1600)
  }

  return (
    <div className="wrap summ" style={{ maxWidth: 1320 }}>
      <section className="summ__card" aria-labelledby="summ-h">
        <div className="summ__h">
          <h2 id="summ-h">Summary</h2>
          {text && (
            <button className="btn btn--secondary btn--sm" type="button" onClick={() => void copy()}>
              {copied ?? 'Copy summary'}
            </button>
          )}
        </div>
        {text && (
          <p className="summ__p">
            <Cited text={text} cite={cite} />
          </p>
        )}
        {hidden.length > 0 && <Guard verified={sources} hidden={hidden} />}
        <p className="small">Each number opens its source above. The paragraph was written by the model and checked against the graph like every citation.</p>
      </section>
    </div>
  )
}
