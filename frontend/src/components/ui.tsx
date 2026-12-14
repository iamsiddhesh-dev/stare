import { Link } from 'react-router-dom'
import { ApiError } from '../api'
import { useEffect, useRef, useState, type CSSProperties, type ElementType, type ReactNode } from 'react'
import { useInView, useReducedMotion } from '../lib/hooks'
import { cx } from '../lib/format'
import { CloseIcon } from './art'

interface RevealProps {
  as?: ElementType
  /** Stagger step, 1 to 4. */
  d?: number
  className?: string
  style?: CSSProperties
  id?: string
  role?: string
  'aria-label'?: string
  children?: ReactNode
}

/** Rises into place when first seen; highlighter strokes and bars inside it follow. */
export function Reveal({ as: Tag = 'div', d, className, children, ...rest }: RevealProps) {
  const [ref, seen] = useInView<HTMLElement>()
  return (
    <Tag ref={ref} className={cx(className, 'reveal', seen && 'is-in')} data-d={d} {...rest}>
      {children}
    </Tag>
  )
}

interface CountUpProps {
  to: number
  as?: ElementType
  decimals?: number
  prefix?: string
  suffix?: string
  duration?: number
  className?: string
  style?: CSSProperties
}

export function CountUp({ to, as: Tag = 'span', decimals = 0, prefix = '', suffix = '', duration = 1300, ...rest }: CountUpProps) {
  const [ref, seen] = useInView<HTMLElement>()
  const reduced = useReducedMotion()
  const [value, setValue] = useState(0)

  useEffect(() => {
    if (!seen || reduced) return
    const start = performance.now()
    let frame = requestAnimationFrame(function tick(now) {
      const p = Math.min(1, (now - start) / duration)
      setValue(to * (1 - (1 - p) ** 3))
      if (p < 1) frame = requestAnimationFrame(tick)
    })
    // Safety net: animation frames stop in a hidden tab.
    const done = setTimeout(() => setValue(to), duration + 400)
    return () => {
      cancelAnimationFrame(frame)
      clearTimeout(done)
    }
  }, [seen, reduced, to, duration])

  const shown = reduced ? to : value
  const text = decimals ? shown.toFixed(decimals) : Math.round(shown).toLocaleString('en-GB')
  const [whole, fraction] = text.split('.')
  return (
    // Text only, no wrappers: the pages style the spans around these numbers.
    <Tag ref={ref} {...rest}>
      {prefix}
      {whole}
      {fraction !== undefined && (
        <>
          {/* Doto's full stop reads as a cross, so the decimal point is set in the sans. */}
          <i className="dp">.</i>
          {fraction}
        </>
      )}
      {suffix}
    </Tag>
  )
}

export function Seg<T extends string>({ label, options, value, onChange, className }: {
  label: string
  options: { value: T; label: string }[]
  value: T
  onChange: (value: T) => void
  className?: string
}) {
  return (
    <div className={cx('seg', className)} role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={o.value === value} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Badge({ tone, children }: { tone: 'ok' | 'warn' | 'muted' | 'bad'; children: ReactNode }) {
  return (
    <span className={`badge badge--${tone}`}>
      <i />
      {children}
    </span>
  )
}

/** A side panel over the page. Closes on Escape, the close button or a click outside. */
export function Drawer({ open, title, kicker, onClose, children }: {
  open: boolean
  title: string
  /** What kind of thing the panel shows, in small text above the title. */
  kicker?: string
  onClose: () => void
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog ref={ref} className="drawer" aria-label={title} onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}>
      <div className="drawer__h">
        <div className="drawer__t">
          {kicker && <span className="drawer__k">{kicker}</span>}
          <h2>{title}</h2>
        </div>
        <button className="icon-btn" type="button" onClick={onClose} aria-label="Close">
          <CloseIcon />
        </button>
      </div>
      {open && children}
    </dialog>
  )
}

export function Loading({ what }: { what: string }) {
  return (
    <p className="small" role="status" style={{ paddingBlock: 40 }}>
      Loading {what}…
    </p>
  )
}

export function LoadError({ error, retry }: { error: Error; retry: () => void }) {
  // Asking again cannot find what is not there. Saved work is cleared when the demo server restarts.
  const gone = error instanceof ApiError && error.code === 'not_found'
  return (
    <div className="card load-error" role="alert">
      <p className="body">
        {error.message}
        {gone && ' It may have been cleared when the demo server restarted.'}
      </p>
      {gone ? (
        <Link className="btn btn--secondary btn--sm" to="/app">
          Back to matters
        </Link>
      ) : (
        <button className="btn btn--secondary btn--sm" type="button" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  )
}
