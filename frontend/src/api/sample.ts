/** The illustrative matter behind the first example and the landing page. */
export const SAMPLE_FACTS =
  'The applicant, a journalist, was arrested on 3 March 2021 after publishing articles criticising the regional government. He was held in pre-trial detention for 14 months without a review of the lawfulness of his detention. His requests for release were rejected without reasons. During detention he was denied access to a lawyer for the first 48 hours.'
export const SAMPLE_DATE = '2021-03-03'

/** Invented matters for someone with none to hand, one for each of the common rights. */
export const EXAMPLES: { label: string; date: string; facts: string }[] = [
  { label: 'Detention without review', date: SAMPLE_DATE, facts: SAMPLE_FACTS },
  {
    label: 'Police violence',
    date: '2019-05-14',
    facts: 'The applicant, a bus mechanic born in 1988, was taken to the Varnek district police station on 6 April 2017 on suspicion of stealing spare parts. He alleges that two officers handcuffed him to a radiator, beat him on the soles of his feet and his ribs, and kept him without water for nine hours until he signed a confession. A doctor who examined him the next day recorded two fractured ribs and extensive bruising. The prosecutor refused three times to open a criminal investigation, relying only on the officers\' statements. The final domestic decision upholding that refusal was given on 14 May 2019.',
  },
  {
    label: 'Child contact',
    date: '2022-05-12',
    facts: 'The applicant is the father of a girl born in 2015. After the parents separated, the Lindon district court gave the mother sole custody and granted the applicant contact every second weekend. The mother moved to another region and refused all contact. The applicant asked for the order to be enforced seven times. The bailiffs made two visits and imposed one small fine. A court-appointed psychologist was asked for a report only after twenty months, by which time the child said she no longer remembered him. The courts then suspended contact, relying on the long separation. The appeal court upheld that decision on 12 May 2022.',
  },
  {
    label: 'Defamation',
    date: '2016-11-08',
    facts: 'The applicant, a journalist with a regional weekly in Tamsin, published two articles in 2012 about the award of road contracts to a company owned by the brother of the mayor. The articles quoted official documents and asked whether the mayor had favoured his family. The mayor brought a private prosecution for defamation. The courts refused to hear the journalist\'s witnesses or to examine the documents, convicted him, gave him a six-month suspended prison sentence, ordered him to pay damages equal to two years of his salary, and banned him from practising journalism for one year. The appeal court upheld the conviction on 8 November 2016.',
  },
  {
    label: 'Banned protest',
    date: '2020-10-05',
    facts: 'The applicants are members of an association that campaigns against the closure of rural clinics. In May 2018 they notified the mayor of Halvard that they would hold a peaceful march on the main square. The mayor banned the march, citing possible traffic disruption, and proposed no other place or time. A court appeal was heard only after the planned date had passed. When about sixty people nevertheless gathered quietly, the police dispersed them within ten minutes and detained three organisers for the night. Each organiser was later fined for holding an unauthorised assembly. The final decision dismissing their appeals was given on 5 October 2020.',
  },
  {
    label: 'Land seized',
    date: '2015-07-30',
    facts: 'The applicants are three siblings who inherited an orchard of two hectares on the edge of the town of Merrow. In 2008 the municipality took possession of the land to build a bus depot, without a formal expropriation order and without paying anything. The depot was completed in 2010. The applicants claimed restitution or compensation. The courts found that the occupation had been unlawful but held that the land could no longer be returned because a public building stood on it, and that the claim for money was time-barred, the period having started on the day the bulldozers arrived. The supreme court rejected their appeal on 30 July 2015.',
  },
]
