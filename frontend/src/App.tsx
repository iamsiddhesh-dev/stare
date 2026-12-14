import { lazy, Suspense, useEffect, useRef } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { prefersReducedMotion } from './lib/hooks'
import { Landing } from './pages/Landing'

const Analyze = lazy(() => import('./pages/Analyze'))
const Matters = lazy(() => import('./pages/Matters'))
const Matter = lazy(() => import('./pages/Matter'))
const Benchmark = lazy(() => import('./pages/Benchmark'))
const Packs = lazy(() => import('./pages/Packs'))

/** Top of the page on a new route; the named section when the address has a hash. */
function ScrollToTarget() {
  const { pathname, hash, key } = useLocation()
  const last = useRef(pathname)
  useEffect(() => {
    const samePage = last.current === pathname
    last.current = pathname
    if (!hash) {
      // a new page starts at the top at once; a move within a page is scrolled
      window.scrollTo({ top: 0, behavior: samePage && !prefersReducedMotion() ? 'smooth' : 'instant' })
      return
    }
    // The page may still be loading its code or data, so look for the target for a moment.
    let tries = 0
    const timer = setInterval(() => {
      const target = document.getElementById(hash.slice(1))
      if (target) target.scrollIntoView()
      if (target || ++tries > 30) clearInterval(timer)
    }, 50)
    return () => clearInterval(timer)
  }, [pathname, hash, key])
  return null
}

export function App() {
  return (
    <>
      <ScrollToTarget />
      <Suspense fallback={null}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/app" element={<Matters />} />
          <Route path="/app/matters/:id" element={<Matter />} />
          <Route path="/app/analyze" element={<Analyze />} />
          <Route path="/app/packs" element={<Packs />} />
          <Route path="/benchmark" element={<Benchmark />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </>
  )
}
