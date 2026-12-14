/* The brand mark, pixel icons and line icons of the approved design. */

/** Three steps, climbing to the highlighted one: the facts, the path, the source. */
export function Brand({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="5" fill="#14382B" />
      <path fill="#F4F1E8" d="M9 14h14v4H9zM6 22h14v4H6z" />
      <path fill="#E8F05A" d="M12 6h14v4H12z" />
    </svg>
  )
}

/* '#' ink, 'o' green */
const PIXELS = {
  search: ['..####......', '.#....#.....', '#......#....', '#..oo..#....', '#..oo..#....', '#......#....', '.#....#.....', '..####.#....', '.......##...', '........##..', '.........##.', '..........#.'],
  calendar: ['..#.....#...', '############', '#..........#', '############', '#..........#', '#.##.##.##.#', '#..........#', '#.##.oo.##.#', '#....oo....#', '#..........#', '############', '............'],
  quote: ['............', '............', '.###...###..', '.###...###..', '.###...###..', '...#.....#..', '..#.....#...', '.#.....#....', '............', '............', '............', '............'],
  check: ['............', '..........##', '.........##.', '........##..', '.##....##...', '..##..##....', '...####.....', '....##......', '............', 'oooooooooooo', 'oooooooooooo', '............'],
  graph: ['##........##', '##........##', '..#......#..', '...#....#...', '....####....', '....#oo#....', '....#oo#....', '....####....', '...#....#...', '..#......#..', '##........##', '##........##'],
  server: ['############', '#..........#', '#.oo....##.#', '#..........#', '############', '#..........#', '#.oo....##.#', '#..........#', '############', '....#..#....', '..########..', '............'],
  clock: ['....####....', '..##....##..', '.#....#...#.', '.#....#...#.', '#.....#....#', '#.....ooo..#', '#..........#', '.#........#.', '.#........#.', '..##....##..', '....####....', '............'],
  warning: ['.....##.....', '....####....', '....#..#....', '...##..##...', '...#.##.#...', '..##.##.##..', '..#..##..#..', '.##......##.', '.#...##...#.', '##...##...##', '############', '............'],
  scroll: ['.##########.', '#.#........#', '#.#.######.#', '.##........#', '..#.######.#', '..#........#', '..#.####...#', '..#........#', '..#.oooo...#', '..#........#', '..##########', '............'],
} as const

export type PixelName = keyof typeof PIXELS

/** Horizontal runs of one colour become one rect. */
function runs(rows: readonly string[]) {
  return rows.flatMap((row, y) =>
    [...row.matchAll(/#+|o+/g)].map((m) => ({ x: m.index, y, width: m[0].length, green: m[0][0] === 'o' })),
  )
}

export function PixelIcon({ name, size }: { name: PixelName; size?: number }) {
  const rows = PIXELS[name]
  return (
    <span>
      <svg
        className="px-icon"
        viewBox={`0 0 ${rows[0].length} ${rows.length}`}
        aria-hidden="true"
        shapeRendering="crispEdges"
        style={size ? { width: size, height: size } : undefined}
      >
        {runs(rows).map((r) => (
          <rect key={`${r.x}-${r.y}`} x={r.x} y={r.y} width={r.width} height="1" className={r.green ? 'px-green' : undefined} fill={r.green ? 'var(--color-green-3)' : 'currentColor'} />
        ))}
      </svg>
    </span>
  )
}

export const MenuIcon = () => (
  <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
    <path d="M3 6h14M3 10h14M3 14h14" />
  </svg>
)

export const CloseIcon = () => (
  <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
    <path d="M5 5l10 10M15 5 5 15" />
  </svg>
)

export const CopyIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
    <path d="M5.5 5.5h8v8h-8zM10.5 5.5v-3h-8v8h3" />
  </svg>
)

export const ArrowIcon = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
    <path d="M3 8h10M9 4l4 4-4 4" />
  </svg>
)
