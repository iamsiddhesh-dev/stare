import { useEffect, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { api } from '../api'
import { useAsync, useInView } from '../lib/hooks'
import { cx, day } from '../lib/format'
import { Brand, CloseIcon, MenuIcon } from './art'

export const REPO_URL = 'https://github.com/iamsiddhesh-dev/stare'

/** `site` heads the public pages, `app` the signed-in screens (which run full width). */
export function Header({ variant }: { variant: 'site' | 'app' }) {
  const location = useLocation()
  const here = location.pathname + location.hash
  const [openAt, setOpenAt] = useState<string | null>(null)
  const open = openAt === here
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const app = variant === 'app'
  const full = app ? { maxWidth: 'none' } : undefined

  return (
    <header className={cx('head', scrolled && 'is-scrolled')}>
      <button
        className="skip"
        type="button"
        onClick={() => {
          const main = document.getElementById('main')
          if (!main) return
          main.tabIndex = -1
          main.focus()
        }}
      >
        Skip to content
      </button>
      <div className="wrap head__in" style={full}>
        <Link className="brand" to="/" aria-label="Stare, home">
          <Brand />
          <b>Stare</b>
        </Link>
        {app ? (
          <nav className="nav" aria-label="App">
            <NavLink to="/app/analyze">Analyze</NavLink>
            <Link to="/app" aria-current={/^\/app(\/matters|\/?$)/.test(location.pathname) ? 'page' : undefined}>
              Matters
            </Link>
            <NavLink to="/app/packs">Law packs</NavLink>
          </nav>
        ) : (
          <nav className="nav" aria-label="Main">
            <Link to="/#how">How it works</Link>
            <NavLink to="/benchmark">Benchmark</NavLink>
            <Link to="/#faq">FAQ</Link>
          </nav>
        )}
        <div className="head__end">
          {app ? (
            <span className="avatar" title="Demo user: A. Novak">
              AN
            </span>
          ) : (
            <span className="lift">
              <Link className="btn btn--primary btn--sm" to="/app/analyze">
                Try the demo
              </Link>
            </span>
          )}
          <button className="icon-btn menu" type="button" aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open} onClick={() => setOpenAt(open ? null : here)}>
            {open ? <CloseIcon /> : <MenuIcon />}
          </button>
        </div>
      </div>
      <nav className={cx('wrap sheet', open && 'is-open')} style={full} aria-label="Menu">
        {app ? (
          <>
            <Link to="/app/analyze">Analyze</Link>
            <Link to="/app">Matters</Link>
            <Link to="/app/packs">Law packs</Link>
            <Link to="/benchmark">Benchmark</Link>
            <Link to="/">About Stare</Link>
          </>
        ) : (
          <>
            <Link to="/app/analyze">
              Try the demo <span>→</span>
            </Link>
            <Link to="/#how">How it works</Link>
            <Link to="/benchmark">Benchmark</Link>
            <Link to="/#faq">FAQ</Link>
          </>
        )}
      </nav>
    </header>
  )
}

export function Footer() {
  const { data } = useAsync(() => api.benchmark(), 'snapshot')
  const snapshot = data?.graph_snapshot
  const [line, seen] = useInView<HTMLHeadingElement>()
  return (
    <footer className="foot ruled-green">
      <div className="wrap">
        <div className="foot__top">
          <h2 ref={line} className={cx('h2', seen && 'is-in')} style={{ maxWidth: '12em' }}>
            Every answer should <span className="hl">stand by its source.</span>
          </h2>
          <div className="flex flex-wrap gap-3.5">
            <Link className="btn btn--on-green" to="/app/analyze">
              Try the demo
            </Link>
            <a className="btn btn--line-green" href={REPO_URL}>
              View on GitHub
            </a>
          </div>
        </div>
        <div className="foot__cols">
          <div>
            <h3>Product</h3>
            <ul>
              <li><span>[1]</span><Link to="/app/analyze">Analyze a matter</Link></li>
              <li><span>[2]</span><Link to="/app">Matters</Link></li>
              <li><span>[3]</span><Link to="/app/packs">Law packs</Link></li>
            </ul>
          </div>
          <div>
            <h3>Method</h3>
            <ul>
              <li><span>[4]</span><Link to="/#how">How it works</Link></li>
              <li><span>[5]</span><Link to="/benchmark">Benchmark</Link></li>
              <li><span>[6]</span><Link to="/#faq">FAQ</Link></li>
            </ul>
          </div>
          <div>
            <h3>Sources</h3>
            <ul>
              <li><span>[7]</span><a href="https://www.echr.coe.int/documents/d/echr/convention_ENG">Convention text</a></li>
              <li><span>[8]</span><a href="https://huggingface.co/datasets/coastalcph/lex_glue">LexGLUE dataset</a></li>
              <li><span>[9]</span><a href="https://hydradb.com/">HydraDB</a></li>
            </ul>
          </div>
          <div>
            <h3>Project</h3>
            <ul>
              <li><span>[10]</span><a href={REPO_URL}>GitHub</a></li>
              <li><span>[11]</span><Link to="/benchmark#reproduce">Reproduce the results</Link></li>
            </ul>
          </div>
        </div>
      </div>
      <div className="wrap" aria-hidden="true">
        <p className="foot__mark">stare</p>
      </div>
      <div className="wrap foot__bar">
        {snapshot && (
          <span>
            <span className="live-dot" />
            Graph snapshot {day(snapshot.date)} · {snapshot.nodes.toLocaleString('en-GB')} nodes · {snapshot.edges.toLocaleString('en-GB')} edges
          </span>
        )}
        <span>Built for the HydraDB “Prove It” hackathon, 2026.</span>
        <span style={{ marginLeft: 'auto' }}>A research tool, not legal advice.</span>
      </div>
    </footer>
  )
}
