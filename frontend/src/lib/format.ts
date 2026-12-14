const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** `2021-03-03` -> `3 Mar 2021`. Works on the date part, so no time zone can shift the day. */
export function day(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return `${d} ${MONTHS[m - 1]} ${y}`
}

/** `2021-03-03` -> `03 Mar 2021`, for columns. */
export function paddedDay(iso: string): string {
  return day(iso).padStart(11, '0')
}

/** Clock time as the server wrote it, with its zone. */
export function clock(iso: string): string {
  const zone = iso.endsWith('+05:30') ? 'IST' : iso.endsWith('Z') ? 'UTC' : iso.slice(-6)
  return `${iso.slice(11, 16)} ${zone}`
}

export function percent(share: number, digits = 0): string {
  return `${(share * 100).toFixed(digits)}%`
}

export function signed(value: number): string {
  return `${value < 0 ? '−' : '+'}${Math.abs(value).toFixed(1)}`
}

export function articleName(id: string): string {
  return id === 'P1-1' ? 'Protocol 1, Art. 1' : `Article ${id}`
}

/** A source id as a reader would name it: `case:5356` -> `LexGLUE #5356`. */
export function sourceName(id: string): string {
  if (id.startsWith('case:')) return `LexGLUE #${id.slice(5)}`
  const protocol = /^echr:P(\d+)-(\d+)$/.exec(id)
  if (protocol) return protocol[1] === '1' ? `Protocol 1, Art. ${protocol[2]}` : `Protocol ${protocol[1]}, Art. ${protocol[2]}`
  return id.startsWith('echr:') ? `Art. ${id.slice(5)}` : id
}

/** The same bands as `lift_words` in core/retrievers/graph.py. */
export function liftWords(lift: number): string {
  if (lift >= 1.2) return 'more common than usual for cases like this'
  if (lift >= 0.8) return 'about as common as in all past cases'
  return 'less common than usual for cases like this'
}

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(' ')
}
