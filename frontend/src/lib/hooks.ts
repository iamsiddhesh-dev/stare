import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'

const REDUCE = '(prefers-reduced-motion: reduce)'

export function prefersReducedMotion(): boolean {
  return window.matchMedia(REDUCE).matches
}

export function useReducedMotion(): boolean {
  return useSyncExternalStore((onChange) => {
    const query = window.matchMedia(REDUCE)
    query.addEventListener('change', onChange)
    return () => query.removeEventListener('change', onChange)
  }, prefersReducedMotion)
}

/** Whether a CSS media query holds, kept up to date. */
export function useMediaQuery(media: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const query = window.matchMedia(media)
      query.addEventListener('change', onChange)
      return () => query.removeEventListener('change', onChange)
    },
    () => window.matchMedia(media).matches,
  )
}

/**
 * True once the element has been on screen. Anything already visible when it mounts counts at
 * once, without waiting for the observer. Returns a callback ref, so it also works for elements
 * that appear later.
 */
export function useInView<T extends Element = HTMLDivElement>(
  /** How far above the bottom of the screen the element must reach, in per cent. */
  margin = 8,
): [(node: T | null) => void, boolean] {
  const [node, setNode] = useState<T | null>(null)
  const [seen, setSeen] = useState(false)

  useEffect(() => {
    if (!node || seen) return
    // A margin, not a visible share: an element taller than the screen must still count.
    const observer = new IntersectionObserver((entries) => entries.some((e) => e.isIntersecting) && setSeen(true), {
      rootMargin: `0px 0px -${margin}% 0px`,
    })
    observer.observe(node)
    const frame = requestAnimationFrame(() => {
      const box = node.getBoundingClientRect()
      if (box.top < window.innerHeight * 0.92 && box.bottom > 0) setSeen(true)
    })
    return () => {
      observer.disconnect()
      cancelAnimationFrame(frame)
    }
  }, [node, seen, margin])

  return [setNode, seen]
}

interface AsyncState<T> {
  data: T | null
  error: Error | null
  reload: () => void
  set: (data: T) => void
}

/** Load something once per `key`. */
export function useAsync<T>(load: () => Promise<T>, key: string): AsyncState<T> {
  const [state, setState] = useState<{ key: string; data: T | null; error: Error | null }>({
    key,
    data: null,
    error: null,
  })
  const [attempt, setAttempt] = useState(0)
  const loader = useRef(load)

  useEffect(() => {
    loader.current = load
  })

  useEffect(() => {
    let live = true
    loader.current().then(
      (data) => live && setState({ key, data, error: null }),
      (error: Error) => live && setState({ key, data: null, error }),
    )
    return () => {
      live = false
    }
  }, [key, attempt])

  const fresh = state.key === key
  const reload = useCallback(() => setAttempt((n) => n + 1), [])
  const set = useCallback((data: T) => setState({ key, data, error: null }), [key])
  return { data: fresh ? state.data : null, error: fresh ? state.error : null, reload, set }
}

export function useTitle(title: string): void {
  useEffect(() => {
    document.title = title
  }, [title])
}

/** Types `text` out, or shows it at once under reduced motion. Starts when `active` is true. */
export function useTypewriter(text: string, active: boolean, charsPerSecond = 70): string {
  const reduced = useReducedMotion()
  const [length, setLength] = useState(0)

  useEffect(() => {
    if (!active || reduced) return
    const step = Math.ceil(charsPerSecond / 30)
    const timer = setInterval(() => {
      setLength((n) => {
        if (n + step >= text.length) clearInterval(timer)
        return Math.min(text.length, n + step)
      })
    }, 33)
    return () => clearInterval(timer)
  }, [text, active, reduced, charsPerSecond])

  return reduced ? text : text.slice(0, length)
}
