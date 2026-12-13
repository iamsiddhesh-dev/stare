import { useState } from 'react'
import type { EvidenceRow } from '../../api/types'
import { Seg } from '../../components/ui'
import { articleName, percent } from '../../lib/format'

/** The graph's numbers for every article, with no verdict. */
export function Evidence({ rows, selected }: { rows: EvidenceRow[]; selected: string | undefined }) {
  const [sort, setSort] = useState<'article' | 'lift'>('article')
  if (!rows.length) return null
  const sorted = sort === 'lift' ? [...rows].sort((a, b) => b.lift - a.lift) : rows
  const seeds = rows[0].seeds

  return (
    <div className="wrap ev" style={{ maxWidth: 1320 }}>
      <div className="ev__h">
        <div>
          <h2 id="ev-h">Evidence across all {rows.length} articles</h2>
          <p className="body">What the graph found for every article before the model wrote its answer. Numbers only: the verdicts above are the model’s, and you can check them against this.</p>
        </div>
        <Seg label="Sort the evidence" options={[{ value: 'article', label: 'Article order' }, { value: 'lift', label: 'Highest lift' }]} value={sort} onChange={setSort} />
      </div>
      <div className="evbox">
        <table className="et" aria-labelledby="ev-h">
          <thead>
            <tr>
              <th scope="col" style={{ width: '22%' }}>Article</th>
              <th scope="col" style={{ width: '17%' }}>Similar past cases alleging it</th>
              <th scope="col" className="r" style={{ width: '10%' }}>Usual rate</th>
              <th scope="col" className="r" style={{ width: '8%' }}>Lift</th>
              <th scope="col" style={{ width: '28%' }}>Convention concepts in the facts</th>
              <th scope="col" className="r" style={{ width: '15%' }}>Found violated</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((r) => (
              <tr key={r.article} className={r.article === selected ? 'is-sel' : undefined}>
                <th scope="row" className="art">
                  {articleName(r.article)}
                  <small>{r.title}</small>
                </th>
                <td data-l="Similar cases alleging it">
                  <span className="cnt">
                    <span>
                      {r.similar_alleging} of {r.seeds}
                    </span>
                    <i>
                      <b style={{ width: `${(r.similar_alleging / r.seeds) * 100}%` }} />
                    </i>
                  </span>
                </td>
                <td data-l="Usual rate" className="r">{percent(r.prior, 1)}</td>
                <td data-l="Lift" className="r">
                  <span className={r.lift >= 1.5 ? 'lift-v up' : 'lift-v'}>{r.lift.toFixed(1)}×</span>
                </td>
                <td data-l="Concepts in the facts" className="wide">
                  {r.concepts.length ? (
                    <span className="cons">
                      {r.concepts.map((c) => (
                        <span key={c.concept}>“{c.concept}”</span>
                      ))}
                    </span>
                  ) : (
                    <span className="x">None found</span>
                  )}
                </td>
                <td data-l="Found violated" className="r">
                  {r.similar_alleging ? `${r.violated_among_them} of ${r.similar_alleging}` : <span className="x">–</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="ev__foot">
        Similar cases: the {seeds} past ECtHR cases most like these facts. Usual rate: share of all 9,000 past cases alleging the article. Lift: the similarity-weighted share among the {seeds}, divided by the usual rate. Found violated: how many of those similar cases the Court decided against the state on that article.
      </p>
    </div>
  )
}
