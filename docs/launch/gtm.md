# go to market

## the job to be done

A lawyer has a statement of facts and a draft to write. They need to know which provisions are engaged, which version of the law applies, which past decisions help and which hurt, and they need to be able to defend every citation. A practising advocate in India gave me feedback: the slow part is finding and reading citations for a draft, and what helps is precedents for and against, exact sources, the reasoning path and a short summary.

## beachhead

**Human rights and public law litigators, NGOs and legal clinics working with the European Convention on Human Rights, across the 46 Council of Europe states.**

Why this group first:

- One body of law applies to all 46 states, so one pack serves them all.
- The source material is public: the Convention text is official, and LexGLUE gives 9,000 labelled past cases to build and test on.
- The work is fact-first: an application to the Court starts from what happened.
- Dates matter in a way that is easy to get wrong: the filing limit fell from six months to four for final domestic decisions from 1 February 2022.
- NGOs and clinics are small teams with little research time and no appetite for a tool they cannot check.

## expansion: law packs

The engine (graph, retrieval, citation check, dated rules) stays the same. A pack is the statute text, the past decisions and the dated changes for one body of law.

India's change of criminal code is the example. The Bharatiya Nyaya Sanhita replaced the Indian Penal Code on 1 July 2024, so the section that applies depends on the date of the offence, and a section number alone is ambiguous. The preview pack maps 550 entries between the two (306 renumbered, 205 changed, 21 new, 18 deleted). It is statutes only: no case law, not benchmarked.

The order of further packs should follow demand. A candidate needs three things: an official text that can be used, past decisions that can be obtained legally, and dated changes.

## alternatives, and what is different

| what people use today | what it is good at | where stare differs |
|---|---|---|
| Official databases such as HUDOC | complete, authoritative, free | you need to know what to search for; Stare starts from the facts and proposes provisions and similar cases |
| Commercial research platforms and their AI assistants | broad coverage, real case names, editorial work | Stare is open source, shows the graph path behind each answer and states the rule in force on a key date. I have not benchmarked against them |
| General chatbots | fast, fluent | a citation can be invented; in Stare each numbered source has to resolve to a node in the graph |
| A plain retrieval pipeline over case text | cheap to build, and just as accurate on my test | finds similar text; it does not give a path, a usual-rate comparison, dated rules or a list of cases that failed |

Stare does not claim better accuracy. On 300 frozen test cases the graph system matched a vector RAG baseline and the model alone, within noise ([results](../../bench/results/test.md)). The claim is that an answer can be checked.

Gaps I would have to close before anyone relied on it: real case names with links to HUDOC, newer cases than 2016, and accounts with private storage.

## why now

Courts and lawyers are being caught with citations nobody checked. In some of these the invented authority came from a court or tribunal, not from a lawyer.

- **India, July 2026.** In *Pooja Ramesh Singh v. J&K Bank Ltd* (2026 LiveLaw (SC) 653) the Supreme Court set aside two tribunal orders that relied on judgments which did not exist or did not say what was claimed, and called unverified AI precedents advocate misconduct. [LiveLaw](https://www.livelaw.in/supreme-court/citing-ai-generated-fake-precedents-is-advocate-misconduct-judgments-based-on-them-are-void-supreme-court-539634)
- **India, March 2026.** In *Gummadi Usha Rani v. Sure Mallikarjuna Rao* the Supreme Court flagged a trial court that had relied on non-existent judgments. [LiveLaw](https://www.livelaw.in/top-stories/supreme-court-flags-trial-court-citing-ai-generated-fake-judgments-terms-it-misconduct-525097)
- **United Kingdom, June 2025.** *Ayinde v Haringey* [2025] EWHC 1383 (Admin): fake citations in two matters, with referrals to the regulators. [National Archives](https://caselaw.nationalarchives.gov.uk/ewhc/admin/2025/1383)
- **United States, June 2023.** *Mata v. Avianca*: six invented cases and a $5,000 sanction. [Justia](https://law.justia.com/cases/federal/district-courts/new-york/nysdce/1:2022cv01461/575368/54)
- **Scale.** Damien Charlotin's [database](https://www.damiencharlotin.com/hallucinations/) listed 2,419 cases on 12 December 2026.

## who would pay (a hypothesis to test)

Teams that file documents and carry the risk of a bad citation, for a private deployment on their own matters. Clinics and NGOs can run the open source version. I have not tested willingness to pay.

## how I would validate demand

1. **Interviews first.** 15 people who draft Convention applications: litigators, NGO staff, clinic supervisors. Ask them to walk through the last one: where the hours went, how they checked citations, what went wrong.
2. **A timed task.** Give five of them a set of facts, with and without Stare. Measure time to a list of provisions with sources they are willing to sign, and time to verify one citation. The product aims at ten seconds; that is a target, not a measured result.
3. **Judge the precedents.** A lawyer rates the "for" and "against" cases: relevant or not, missed or not. This is the part no benchmark here measures.
4. **One pilot.** A legal clinic using it for a term on anonymised facts. Watch what they return to weekly and what they ignore.
5. **What would stop me.** If people do not open the sources, or the similar cases are mostly irrelevant, or checking takes as long as searching, the premise is wrong and the product has to change before any new pack.
