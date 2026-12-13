import { Fragment, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import type { GraphPath, PathNode } from '../api/types'
import { useInView } from '../lib/hooks'
import { cx } from '../lib/format'

interface Edge {
  d: string
  head: string
  weak: boolean
  label: { x: number; y: number; text: string } | null
}

interface Box {
  l: number
  r: number
  t: number
  b: number
  cx: number
  cy: number
}

/* Layout offsets, not client rects: the nodes' entry transform must not move the edges. */
function box(el: HTMLElement): Box {
  const l = el.offsetLeft
  const t = el.offsetTop
  return { l, t, r: l + el.offsetWidth, b: t + el.offsetHeight, cx: l + el.offsetWidth / 2, cy: t + el.offsetHeight / 2 }
}

const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v))

/** A curve with an arrow head: left to right on wide screens, top to bottom on phones. */
function curve(horizontal: boolean, x1: number, y1: number, x2: number, y2: number, weak: boolean, text: string | null): Edge {
  if (horizontal) {
    const dx = Math.max(14, (x2 - x1) / 2)
    return {
      d: `M${x1} ${y1} C${x1 + dx} ${y1}, ${x2 - dx - 6} ${y2}, ${x2 - 6} ${y2}`,
      head: `M${x2 - 7} ${y2 - 4} L${x2} ${y2} L${x2 - 7} ${y2 + 4} Z`,
      weak,
      label: text && x2 - x1 >= 56 ? { x: (x1 + x2) / 2, y: Math.min(y1, y2) - 8, text } : null,
    }
  }
  const dy = Math.max(10, (y2 - y1) / 2)
  return {
    d: `M${x1} ${y1} C${x1} ${y1 + dy}, ${x2} ${y2 - dy - 6}, ${x2} ${y2 - 6}`,
    head: `M${x2 - 4} ${y2 - 7} L${x2} ${y2} L${x2 + 4} ${y2 - 7} Z`,
    weak,
    label: null,
  }
}

interface Props {
  paths: GraphPath[]
  small?: boolean
  /** Small text under "Facts", e.g. the matter date. */
  factsNote?: string
  cite?: (n: number) => ReactNode
  /** Holds the diagram back until true (used by the landing page animation). */
  show?: boolean
}

export function PathDiagram({ paths, small, factsNote, cite, show = true }: Props) {
  const ref = useRef<HTMLDivElement | null>(null)
  const [inViewRef, seen] = useInView<HTMLDivElement>()
  const [edges, setEdges] = useState<Edge[]>([])
  const [size, setSize] = useState({ w: 0, h: 0 })

  const mids = paths.map((p) => p.nodes[1])
  const article = paths[0]?.nodes.at(-1)

  useLayoutEffect(() => {
    const root = ref.current
    if (!root) return
    const draw = () => {
      const facts = root.querySelector<HTMLElement>('.node--facts')
      const end = root.querySelector<HTMLElement>('.node--article')
      const nodes = root.querySelectorAll<HTMLElement>('.path__mid .node')
      if (!facts || !end || !root.offsetWidth) return
      const F = box(facts)
      const A = box(end)
      const horizontal = A.l > F.r
      const next: Edge[] = []
      nodes.forEach((node, i) => {
        const M = box(node)
        const [, out] = paths[i].edges
        if (horizontal) {
          next.push(curve(true, F.r, clamp(M.cy, F.t + 14, F.b - 14), M.l, M.cy, false, null))
          next.push(curve(true, M.r, M.cy, A.l, clamp(M.cy, A.t + 14, A.b - 14), out.weak, out.label))
        } else {
          next.push(curve(false, clamp(M.cx, F.l + 14, F.r - 14), F.b, M.cx, M.t, false, null))
          next.push(curve(false, M.cx, M.b, clamp(M.cx, A.l + 14, A.r - 14), A.t, out.weak, null))
        }
      })
      setEdges(next)
      setSize({ w: root.offsetWidth, h: root.offsetHeight })
    }
    draw()
    const observer = new ResizeObserver(draw)
    observer.observe(root)
    let live = true
    document.fonts?.ready.then(() => live && draw())
    return () => {
      live = false
      observer.disconnect()
    }
  }, [paths])

  if (!article) return null

  const cites = (node: PathNode) =>
    cite && node.cites.map((n) => <Fragment key={n}>{cite(n)}</Fragment>)

  return (
    <div
      ref={(node) => {
        ref.current = node
        inViewRef(node)
      }}
      className={cx('path', small && 'path--sm', seen && show && 'is-in')}
    >
      <svg className="path__edges" viewBox={`0 0 ${size.w} ${size.h}`} aria-hidden="true">
        {edges.map((e, i) => (
          <g key={i}>
            <path className={cx('e', e.weak && 'e--weak')} d={e.d} />
            <path className={cx('head', e.weak && 'head--weak')} d={e.head} />
            {e.label && (
              <text x={e.label.x} y={e.label.y} textAnchor="middle">
                {e.label.text}
              </text>
            )}
          </g>
        ))}
      </svg>
      <div className="node node--facts">
        <b>Facts</b>
        {factsNote && <small>{factsNote}</small>}
      </div>
      <div className="path__mid">
        {mids.map((node) => (
          <div key={node.id} className={cx('node', node.weak && 'node--weak')}>
            {node.caption && (
              <small>
                {node.caption} {cites(node)}
              </small>
            )}
            <b>{node.label}</b>
          </div>
        ))}
      </div>
      <div className={cx('node node--article', article.weak && 'node--weak')}>
        <span className="dot">{article.label}</span>
        {article.caption && <small>{small ? article.caption.replace(' support', '') : article.caption}</small>}
      </div>
    </div>
  )
}
