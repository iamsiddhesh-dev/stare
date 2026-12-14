import type { AnalyzeRequest, PackId, Provision } from '../../api/types'

export const FACTS_LIMIT = 16_000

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
