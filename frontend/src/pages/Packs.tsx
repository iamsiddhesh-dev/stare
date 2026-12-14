import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { IndiaPack, PackMapping } from '../api/types'
import { Header } from '../components/chrome'
import { CountUp, LoadError, Loading, Reveal, Seg } from '../components/ui'
import { cx, day } from '../lib/format'
import { useAsync, useTitle } from '../lib/hooks'

export default function Packs() {
  useTitle('Law packs · Stare')
  const { data, error, reload } = useAsync(() => api.indiaPack(), 'in-bns')
  return (
    <div className="pg-packs">
      <Header variant="app" />
      <main id="main" className="wrap page">
        <div className="page-h">
          <h1 className="h1">Law packs</h1>
          <p className="lead">A pack is one body of law stored as a dated graph: its provisions, every version of them over time, and the past decisions that apply them. Stare always reads the version in force on your date.</p>
        </div>

        <div className="packs">
          <Reveal as="article" className="pack">
            <div className="pack__t">
              <h2>European Convention on Human Rights</h2>
              <span className="badge badge--ok">
                <i />
                Benchmarked
              </span>
            </div>
            <div className="pstats">
              <div>
                <CountUp as="b" to={46} />
                <span>countries</span>
              </div>
              <div>
                <CountUp as="b" to={62} />
                <span>provisions</span>
              </div>
              <div>
                <CountUp as="b" to={9000} duration={1600} />
                <span>past cases</span>
              </div>
            </div>
            <p className="body">Convention Articles 1 to 59 and Protocol No. 1 Articles 1 to 3, with European Court judgments from 2001 to 2016 (LexGLUE). Last change: 1 Feb 2022, Protocol No. 15.</p>
            <span className="lift" style={{ justifySelf: 'start' }}>
              <Link className="btn btn--primary btn--sm" to="/app/analyze">
                Analyze with this pack
              </Link>
            </span>
          </Reveal>
          <Reveal as="article" className="pack is-on" d={1}>
            <div className="pack__t">
              <h2>India criminal codes: IPC to BNS</h2>
              <span className="badge badge--muted">Preview</span>
            </div>
            <p className="body">The Bharatiya Nyaya Sanhita replaced the Indian Penal Code from 1 July 2024. Which code applies depends on when the offence was committed, and a section number alone no longer tells you. This preview maps the two by date.</p>
            <p className="small">Not benchmarked and no past-case graph yet. Check every mapping against the official text before relying on it.</p>
            <Link className="btn btn--secondary btn--sm" to="/app/packs#map" style={{ justifySelf: 'start' }}>
              See the mapping
            </Link>
          </Reveal>
        </div>

        {error && <LoadError error={error} retry={reload} />}
        {!data && !error && <Loading what="the mapping" />}
        {data && <Mapping pack={data} />}
        <p className="small">Stare is a research tool, not legal advice.</p>
      </main>
    </div>
  )
}

type Code = 'ipc' | 'bns'

const CHANGE: Record<PackMapping['change'], string> = { renumbered: 'Renumbered', changed: 'Changed', new: 'New', deleted: 'Deleted' }

function Mapping({ pack }: { pack: IndiaPack }) {
  const [on, setOn] = useState<Code>('ipc')
  const from = pack.effective_from
  const before = new Date(Date.parse(from) - 86_400_000).toISOString().slice(0, 10)

  const tag = (change: PackMapping['change']) => <span className={cx('tag', change === 'renumbered' ? 'tag--ren' : 'tag--chg')}>{CHANGE[change]}</span>
  const cell = (code: Code, sections: string[]) => (
    <td className={cx('code', on === code && 'is-live')} data-l={code === 'ipc' ? 'Indian Penal Code' : 'Bharatiya Nyaya Sanhita'}>
      {sections.length ? (
        <span className="sec-ref">
          s. {sections.join(', ')} <small>{code.toUpperCase()}</small>
        </span>
      ) : (
        <span className="sec-none">No equivalent</span>
      )}
    </td>
  )

  return (
    <section className="map" id="map" aria-labelledby="map-h">
      <div className="map__h">
        <div>
          <span className="badge badge--muted" style={{ justifySelf: 'start' }}>
            Preview pack
          </span>
          <h2 id="map-h">
            Which code applies to <span className="hl is-in">this offence?</span>
          </h2>
          <p className="body">Pick the date the offence was committed. Stare reads the code that was in force then and shows its counterpart in the other.</p>
        </div>
        <div className="ctrl">
          <span>Date of the offence</span>
          <Seg label="Date of the offence" options={[{ value: 'ipc', label: day(before) }, { value: 'bns', label: day(from) }]} value={on} onChange={setOn} />
        </div>
      </div>
      <div className="rule-card" role="status">
        {on === 'ipc' ? (
          <>
            <b>IPC</b>
            <p>
              <strong>Offence on {day(before)}: the Indian Penal Code applies.</strong> The Sanhita came into force the next day and does not reach back; the IPC is repealed with a savings clause.
            </p>
          </>
        ) : (
          <>
            <b>BNS</b>
            <p>
              <strong>Offence on {day(from)}: the Bharatiya Nyaya Sanhita applies.</strong> Cite the new section numbers, and check the rows marked changed or deleted: the rule itself differs.
            </p>
          </>
        )}
      </div>
      <div className="tbox">
        <table className="t">
          <thead>
            <tr>
              <th scope="col" style={{ width: '20%' }}>Offence</th>
              <th scope="col" style={{ width: '15%' }}>Indian Penal Code</th>
              <th scope="col" style={{ width: '16%' }}>Bharatiya Nyaya Sanhita</th>
              <th scope="col" style={{ width: '12%' }}>Status</th>
              <th scope="col" style={{ width: '37%' }}>What changed</th>
            </tr>
          </thead>
          <tbody>
            {pack.rows.map((row) => (
              <tr key={row.ipc.join() + row.offence}>
                <th scope="row" className="off">
                  {row.offence}
                  {tag(row.change)}
                </th>
                {cell('ipc', row.ipc)}
                {cell('bns', row.bns)}
                <td className="tagc">{tag(row.change)}</td>
                <td className="chg" data-l="What changed">
                  {row.summary}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small">
        {pack.rows.length} sample offences. Offences committed before {day(from)} stay under the Indian Penal Code, which the Sanhita repeals with a savings clause (section 358).{' '}
        {pack.sample ? (
          'These rows are illustrative: the sourced table is not loaded in this build.'
        ) : (
          <>
            Source: <a href={pack.source_url}>{pack.source_label}</a>, checked against the NCRB section table.
          </>
        )}
      </p>
    </section>
  )
}
