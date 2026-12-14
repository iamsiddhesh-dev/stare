import type { AnalyzeRequest, AnalyzeResponse, PackId, Provision } from '../../api/types'

export const FACTS_LIMIT = 16_000

/** The day the Convention came into force: no key date before it can be answered. */
export const MIN_KEY_DATE = '1953-09-03'

export const KEY_DATE_HINT =
  'The date that decides which version of the law applies, e.g. the offence date (India) or the date of the final domestic decision (ECHR filing limit). Not the hearing date.'

/** Past cases are numbers in a public benchmark, so they have no name to show. */
export const CASE_NOTE = 'Anonymised benchmark case; production links to HUDOC.'

export const EMPTY_REQUEST: AnalyzeRequest = { facts: '', date: '', pack: 'echr' }

export const PACKS: { value: PackId; label: string; short: string }[] = [
  { value: 'echr', label: 'European Convention', short: 'ECHR' },
  { value: 'in-bns', label: 'India: IPC → BNS (preview)', short: 'IPC → BNS' },
]

export const packName = (id: PackId) => PACKS.find((p) => p.value === id)!.short

/** "Right to a fair trial" -> "Fair trial", for the narrow provision list. */
export function shortTitle(title: string): string {
  const short = title.replace(/^Right to (an? )?/, '')
  return short[0].toUpperCase() + short.slice(1)
}

const NUMBERS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']
const word = (n: number) => NUMBERS[n] ?? String(n)
const capital = (s: string) => s[0].toUpperCase() + s.slice(1)

/** "Two provisions likely apply; one needs review." */
export function headline(provisions: Provision[]): string {
  const likely = provisions.filter((p) => p.status === 'likely').length
  const review = provisions.length - likely
  const applies = likely === 1 ? 'provision likely applies' : 'provisions likely apply'
  if (!review) return `${capital(word(likely))} ${applies}.`
  if (!likely) return `${capital(word(review))} ${review === 1 ? 'provision needs' : 'provisions need'} review.`
  return `${capital(word(likely))} ${applies}; ${word(review)} ${review === 1 ? 'needs' : 'need'} review.`
}

/** The model read the facts and alleged nothing: whatever is listed comes from similar cases alone. */
export function modelFoundNothing(result: AnalyzeResponse): boolean {
  // the engine's own wording for a provision the graph points to and the model did not (engine.py)
  return result.provisions.length > 0 && result.provisions.every((p) => p.review_reason?.includes('did not find that complaint'))
}

/** Gibberish or another language: the nearest past cases are not near, so their numbers mean little. */
export function resemblesNothing(result: AnalyzeResponse): boolean {
  const rows = result.provisions.flatMap((p) => [...p.precedents.supports, ...p.precedents.against])
  const letters = result.facts.match(/\p{L}/gu)?.length ?? 0
  const latin = result.facts.match(/\p{Script=Latin}/gu)?.length ?? 0
  // real facts score about 0.05 and up; 0.01 is in effect no shared wording at all
  return latin < letters / 2 || (rows.length > 0 && rows.every((row) => row.similarity < 0.01))
}
